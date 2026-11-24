"""Synthetic powertrain system generator: structure families / compositions (structures.yaml) -> Graph (.mdl + Python sim).

Deterministic per seed. Generic textbook structures only; no AT model content. Inputs: throttle [0,100] (7 pchip control
points on [0,50] s) and brake [0,100] (3 control points). Outputs: speed (mph), engine rpm, gear.
Composition = slots (input, source, coupling, gearbox, shift, vehicle, load, brake, modifiers, controller) as in structures.yaml.
Gaps vs. yaml (documented in research/laya_ft_generator.md): StateflowChart families are primitive-block hysteresis /
counters; RateLimiter and DeadZone are composites of Sum/Saturate/UnitDelay (exact semantics); Backlash unused;
TransportDelay is the Simulink Delay block; wait_ticks of the shift state machine is not modelled.
"""
from __future__ import annotations

import json
import math
import zlib
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import yaml

from . import blocks as B
from .graph import H, Graph, make_inputs

HERE = Path(__file__).parent
SPEC = yaml.safe_load((HERE / "structures.yaml").read_text())
SLOTS = SPEC["compositions"]["slots"]
INPUT_RANGES = [(0.0, 100.0), (0.0, 100.0)]
N_CP = [7, 3]
MPH = 2.23694

# ---- frozen generator / input distribution (research/laya_ft_plan.md §5); bump on any change
GENERATOR_VERSION = "v2.1"
AW_SHARE_SALT = "pi_aw"     # PI variant = crc32(f"pi_aw|{seed}") parity: even -> antiwindup, odd -> masked (~50 %)
AW_KB_MAX = 10.0            # cap on the back-calculation gain (Euler h = 0.01 -> kb*h <= 0.1)
N_RUNS = 300
SOBOL_SEED0 = 31000         # per-model scrambled Sobol seed = SOBOL_SEED0 + model seed


def pi_antiwindup(seed: int) -> bool:
    """Deterministic 50/50 assignment of the PI variant, independent of every other random draw of the model."""
    return zlib.crc32(f"{AW_SHARE_SALT}|{seed}".encode()) % 2 == 0


def brake_zero_runs(n: int = N_RUNS) -> np.ndarray:
    """Runs whose brake is identically 0: the first n//2 run indices (0..149 of 300), the same for every model.
    Chosen over odd indices because the parity of a Sobol index is strongly tied to one coordinate (odd-index rule:
    |Spearman| 0.86 with a throttle feature); the first-half block has max |rho| <= 0.08 over the 60 throttle
    features (checked over 20 design seeds, research/laya_ft_antiwindup_v2.md)."""
    return np.arange(n) < n // 2


def design(seed: int, n: int = N_RUNS):
    """Frozen input distribution (v2). Unit scrambled-Sobol design over throttle (7 cp) + brake (3 cp), seed
    SOBOL_SEED0 + seed; brake control points set to 0 on brake_zero_runs() (runs 0..n/2-1, exactly half), others as sampled.
    Returns (U_unit (n, 10), control points per input in physical units)."""
    import warnings
    from scipy.stats import qmc
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        Uu = qmc.Sobol(sum(N_CP), scramble=True, seed=SOBOL_SEED0 + seed).random(n)
    Uu[brake_zero_runs(n), N_CP[0]:] = 0.0
    cps, k0 = [], 0
    for (lo, hi), k in zip(INPUT_RANGES, N_CP):
        cps.append(lo + Uu[:, k0:k0 + k] * (hi - lo)); k0 += k
    return Uu, cps

SYN = {
    "throttle": ["throttle", "pedal_pos", "accel_cmd", "gas"], "brake": ["brake", "brake_pedal", "decel_cmd"],
    "speed": ["speed", "veh_speed", "v_mph", "velocity"], "rpm": ["rpm", "engine_rpm", "n_eng", "revs"],
    "gear": ["gear", "gear_sel", "ratio_idx", "step"],
}


@dataclass
class Gen:
    graph: Graph
    families: list
    slots: dict
    seed: int
    meta: dict = field(default_factory=dict)


class Namer:
    def __init__(self, rng):
        self.rng, self.used, self.k = rng, set(), 0

    def __call__(self, role):
        r = self.rng.random()
        base = role
        if role in SYN and r < 0.6:
            base = SYN[role][int(self.rng.integers(len(SYN[role])))]
        elif r < 0.25:
            self.k += 1
            base = f"blk{self.k:02d}"
        elif r < 0.5:
            base = "".join(w.capitalize() for w in role.split("_"))
        n, i = base, 1
        while n in self.used:
            i += 1; n = f"{base}_{i}"
        self.used.add(n)
        return n


def U(rng, lo, hi, log=False):
    return float(math.exp(rng.uniform(math.log(lo), math.log(hi)))) if log else float(rng.uniform(lo, hi))


def P(fam, key):
    return SPEC["families"][[f["id"] for f in SPEC["families"]].index(fam)]["params"][key]


class Builder:
    def __init__(self, seed, slots, pi_aw=None):
        self.pi_aw = pi_antiwindup(seed) if pi_aw is None else bool(pi_aw)
        self.rng = np.random.default_rng(seed)
        self.nm = Namer(self.rng)
        self.g = Graph(f"syn_{seed:05d}")
        self.slots, self.fams = slots, []
        self.probe = {}
        self.seed = seed

    # ---- primitives
    def add(self, role, blk, *ins):
        return self.g.add(self.nm(role), blk, *ins)

    def const(self, role, v):
        return self.add(role, B.Constant(value=float(v)))

    def gain(self, role, k, u):
        return self.add(role, B.Gain(k=float(k)), u)

    def sat(self, role, lo, hi, u):
        return self.add(role, B.Saturation(lo=float(lo), hi=float(hi)), u)

    def lag(self, role, tau, u, K=1.0):
        return self.add(role, B.TransferFcn(K=float(K), tau=float(tau)), u)

    def rate_limiter(self, role, rate, u, ic=0.0):
        """y = prev + clip(u - prev, -r h, r h); prev = UnitDelay(y)."""
        g, h = self.g, self.g.h
        prev = g.declare(self.nm(role + "_prev"), B.UnitDelay(ic=ic, h=h))
        d = self.add(role + "_err", B.Sum("+-"), u, prev)
        c = self.sat(role + "_clip", -rate * h, rate * h, d)
        y = self.add(role, B.Sum("++"), prev, c)
        g.connect(prev, y)
        return y

    def dead_zone(self, role, w, u):
        s = self.sat(role + "_in", -w, w, u)
        return self.add(role, B.Sum("+-"), u, s)

    def fam(self, f):
        self.fams.append(f)

    # ---- the system
    def build(self):
        rng, g, S = self.rng, self.g, self.slots
        thr = g.inport(self.nm("throttle")); brk = g.inport(self.nm("brake"))
        # vehicle speed state (declared; wired at the end)
        vst = g.declare(self.nm("speed_state"), B.Integrator(ic=0.0))
        spd = self.sat("speed_mph", 0, 160, self.gain("unit_conv", MPH, vst)); self.fam("vehicle_longitudinal")
        spd_ms = self.gain("to_ms", 1 / MPH, spd)
        # measured speed (optional sensor lag)
        mods = S["modifiers"]
        meas = spd
        if "first_order_lag_sensor" in mods:
            self.fam("first_order_lag_sensor"); meas = self.lag("speed_filt", U(rng, *P("first_order_lag_sensor", "tau_s"), log=True), spd)
        # input slot
        t_in = thr
        if S["input"] == "driver_input_shaping":
            self.fam("driver_input_shaping")
            w = U(rng, *P("driver_input_shaping", "dead_zone_width"))
            t_in = self.dead_zone("pedal_dz", w, t_in)
            t_in = self.rate_limiter("pedal_rl", U(rng, *P("driver_input_shaping", "rate_limit_per_s"), log=True), t_in)
            if rng.random() < 0.7:
                t_in = self.lag("pedal_lag", U(rng, *P("driver_input_shaping", "tau_s"), log=True), t_in)
        elif S["input"] == "throttle_brake_interlock":
            self.fam("throttle_brake_interlock")
            on = self.add("brake_on", B.RelOp(op=">"), brk, self.const("brake_th", U(rng, *P("throttle_brake_interlock", "brake_threshold"))))
            t_in = self.add("gate", B.Switch(thr=0.5), self.const("zero", 0.0), on, t_in)
        # controller
        if S["controller"] != "none":
            self.fam(S["controller"])
            ref = self.const("speed_ref", U(rng, 20, 90))
            err = self.add("error", B.Sum("+-"), ref, meas)
            if S["controller"] == "cruise_pi_controller":
                kp_v = U(rng, *P("cruise_pi_controller", "kp"))
                kp = self.gain("kp", kp_v, err)
                ki_v = U(rng, *P("cruise_pi_controller", "ki"))
                ki = self.gain("ki", ki_v, err)
                if not self.pi_aw:
                    # variant "masked" (generator v1 structure, kept on purpose): plain integrator, winds up
                    integ = self.add("integ", B.Integrator(ic=0.0), ki)
                    cmd = self.sat("throttle_sat", 0, 100, self.add("pi_sum", B.Sum("++"), kp, integ))
                else:
                    # variant "antiwindup": back-calculation, dI/dt = ki*e + kb*(sat(u) - u), kb = 1/Tt, Tt = Ti = kp/ki.
                    # Extra blocks get fixed names (no Namer / rng use) so every other draw equals the masked variant.
                    integ = g.declare(self.nm("integ"), B.Integrator(ic=0.0))
                    u = self.add("pi_sum", B.Sum("++"), kp, integ)
                    cmd = self.sat("throttle_sat", 0, 100, u)
                    d = g.add(f"{integ}_aw_err", B.Sum("+-"), cmd, u)
                    kb = g.add(f"{integ}_aw_kb", B.Gain(k=float(min(ki_v / kp_v, AW_KB_MAX))), d)
                    g.connect(integ, g.add(f"{integ}_aw_in", B.Sum("++"), ki, kb))
                    self.fam("cruise_pi_antiwindup")
            else:
                band = U(rng, *P("cruise_bangbang", "band"))
                tb = self.add("relay_arg", B.Sum("+-"), err, self.const("band", -band))
                cmd = self.add("relay", B.Switch(thr=0.5), self.const("full_throttle", U(rng, 40, 100)),
                               self.add("below", B.RelOp(op=">"), tb, self.const("zero", 0.0)), self.const("zero_cmd", 0.0))
            drv = t_in
            t_in = self.add("throttle_eff", B.MinMax("max", 2), t_in, cmd)
            self.probe = {"driver": drv, "cmd": cmd, "engine_in": t_in}
        # shift -> gear
        gearbox = S["gearbox"]
        n_gears = int(rng.integers(2, 7)) if gearbox == "multi_ratio_gearbox" else 1
        gear = None
        if gearbox == "multi_ratio_gearbox":
            gear = self.shift(S["shift"], meas, t_in, n_gears)
            if "unit_delay_sampling" in mods:
                self.fam("unit_delay_sampling")
                gear = self.add("z1", B.UnitDelay(ic=1.0, h=g.h), gear)
        # gearbox ratio
        wheel_r = U(rng, *P("vehicle_longitudinal", "wheel_radius_m"))
        wheel_rpm = self.gain("wheel_rpm", 60 / (2 * math.pi * wheel_r), spd_ms)
        if gearbox == "fixed_ratio_gearbox":
            self.fam(gearbox); rho = self.const("ratio", U(rng, *P(gearbox, "ratio")))
        elif gearbox == "multi_ratio_gearbox":
            self.fam(gearbox)
            r1, rt = U(rng, *P(gearbox, "ratio_first")), U(rng, *P(gearbox, "ratio_top"))
            tab = np.geomspace(r1, rt, n_gears) if n_gears > 1 else np.array([r1])
            rho = self.add("ratio_table", B.Lookup1D(x=list(range(1, n_gears + 1)) if n_gears > 1 else [1, 2], y=list(tab) if n_gears > 1 else [r1, r1]), gear)
        else:
            self.fam(gearbox)
            lo_, hi_ = P(gearbox, "ratio_range")
            sp_ax = np.linspace(0, 160, 5); th_ax = np.array([0, 25, 50, 100.0])
            T = np.array([[hi_ * (1 - 0.5 * (j / 4)) * (1 - 0.15 * i / 3) for j in range(5)] for i in range(4)])
            T = np.clip(T, lo_, hi_)
            rm = self.add("ratio_map", B.Lookup2D(r=list(th_ax), c=list(sp_ax), T=T.tolist()), t_in, spd)
            rho = self.sat("ratio_sat", lo_, hi_, self.rate_limiter("ratio_slew", U(rng, *P(gearbox, "slew_per_s")), rm, ic=hi_))
        rpm_in = self.add("rpm_in", B.Product("**"), rho, wheel_rpm)
        # source
        src = S["source"]; self.fam(src)
        eng_state = None
        if src == "engine_torque_map":
            mx = U(rng, *P(src, "max_rpm")); idle = U(rng, *P(src, "idle_rpm")); peak = U(rng, *P(src, "peak_torque_Nm"))
            J = U(rng, *P(src, "inertia_kgm2"))
            eng_state = g.declare(self.nm("engine_speed"), B.Integrator(ic=idle))
            E = self.sat("rpm_lim", 0, mx * 1.05, eng_state)
            tr_ax, cj = np.array([0, 10, 25, 50, 75, 100.0]), np.linspace(0, mx, 7)
            shape = np.clip(1 - ((cj - 0.55 * mx) / (0.7 * mx)) ** 2, 0.3, 1.0)
            T = np.array([[peak * (t / 100) ** 0.8 * s - 0.08 * peak * (1 - t / 100) * (c / mx) for s, c in zip(shape, cj)] for t in tr_ax])
            Te = self.add("torque_map", B.Lookup2D(r=list(tr_ax), c=list(cj), T=T.tolist()), t_in, E)
            cJ = 60 / (2 * math.pi * J)
        elif src == "engine_first_order":
            Tg = self.lag("torque_lag", U(rng, *P(src, "tau_s")), self.gain("torque_gain", U(rng, *P(src, "gain_Nm_per_pct")), t_in))
            Traw = Tg
        elif src == "engine_with_delay":
            n = max(5, int(round(U(rng, *P(src, "delay_s")) / g.h)))
            d = self.add("delay", B.Delay(n=n, h=g.h), t_in)
            Traw = self.gain("gain", U(rng, 1.5, 4.5), d)
        else:
            pk = U(rng, *P(src, "peak_torque_Nm")); base = U(rng, *P(src, "base_rpm"))
            cmd = self.lag("current_lag", U(rng, *P(src, "tau_s")), self.gain("cmd_scale", pk / 100, t_in))
            rpm_ax = np.array([0, base, base * 1.8, base * 2.6])
            env = self.add("envelope", B.Lookup1D(x=list(rpm_ax), y=[pk, pk, pk * 0.55, pk * 0.35]), rpm_in)
            Traw = self.add("limiter", B.MinMax("min", 2), cmd, env)
            E = self.gain("motor_rpm", 1.0, rpm_in)
        if src not in ("engine_torque_map",):
            if src != "electric_motor_drive":
                idle = U(rng, 600, 1000); mx = U(rng, 4500, 7500)
                Er = self.add("rpm_sum", B.Sum("++"), rpm_in, self.gain("slip_gain", U(rng, 2, 8), Traw))
                E = self.sat("rpm_lim", idle, mx, Er)
                if src == "engine_first_order":
                    der = self.add("rpm_derate", B.Lookup1D(x=[0, 0.6 * mx, mx], y=[1.0, 1.0, U(rng, 0.2, 0.5)]), E)
                    Te = self.add("derated", B.Product("**"), Traw, der)
                else:
                    Te = Traw
            else:
                Te = Traw
        if "battery_power_limit" in mods and src == "electric_motor_drive":
            self.fam("battery_power_limit")
            cap = U(rng, *P("battery_power_limit", "capacity_kWh"))
            soc = g.declare(self.nm("soc"), B.Integrator(ic=1.0))
            der = self.add("derate", B.Lookup1D(x=[0, 0.1, 0.25, 1.0], y=[0.0, 0.4, 1.0, 1.0]), soc)
            Te = self.add("limited_power", B.Product("**"), Te, der)
            pw = self.gain("pwr_scale", 1e-3 / (cap * 3600) * 2 * math.pi / 60, self.add("power", B.Product("**"), Te, E))
            g.connect(soc, self.gain("inv_capacity", -1.0, pw))
        if "engine_start_stop_fsm" in mods and src != "electric_motor_drive":
            self.fam("engine_start_stop_fsm")
            x = self.add("keep_alive", B.Sum("++"), t_in, self.gain("spd_w", 0.5, spd))
            on = g.hysteresis(self.nm("engine_on"), x, 1.0, 6.0, init=1.0)
            Te = self.add("gated", B.Product("**"), Te, on)
        if "derived_signal_filters" in mods:
            self.fam("derived_signal_filters")
            mem = g.declare(self.nm("memory"), B.UnitDelay(ic=0.0, h=g.h))
            ext = self.add("running_extreme", B.MinMax("max", 2), spd, mem)
            g.connect(mem, ext)
        # coupling
        cp = S["coupling"]
        if cp != "none":
            self.fam(cp)
        Tc = Te; imp = None
        if cp == "torque_converter":
            Es = self.add("e_safe", B.MinMax("max", 2), E, self.const("rpm_floor", 100.0))
            ratio = self.add("speed_ratio", B.Product("*/"), rpm_in, Es)
            r_ax = [0.0, 0.5, 0.85, 0.95, 1.2]
            tr0 = U(rng, *P(cp, "torque_ratio_at_stall"))
            trat = self.add("torque_ratio", B.Lookup1D(x=r_ax, y=[tr0, 1 + (tr0 - 1) * 0.5, 1.05, 1.0, 1.0]), ratio)
            if src == "engine_torque_map":
                k0 = U(rng, *P(cp, "k_factor_range"))
                kf = self.add("k_factor", B.Lookup1D(x=r_ax, y=[k0 * 1.3, k0 * 1.2, k0, k0 * 1.1, k0 * 1.6]), ratio)
                q = self.add("quotient", B.Product("*/"), E, kf)
                imp = self.sat("impeller_sat", 0, 800, self.add("square", B.Fcn(c2=1.0), q))
                Tc = self.add("turbine_torque", B.Product("**"), imp, trat)
            else:
                Tc = self.add("turbine_torque", B.Product("**"), Te, trat)
        elif cp == "lockup_clutch":
            capy = U(rng, *P(cp, "capacity_Nm"))
            eng = self.add("engage_cmd", B.Lookup1D(x=[0, 20, 50, 160], y=[0.0, 0.0, 1.0, 1.0]), spd)
            eng = self.rate_limiter("engage_slew", U(rng, *P(cp, "slew_per_s")), eng)
            capt = self.add("capacity", B.Sum("++"), self.gain("cap_var", 0.65 * capy, eng), self.const("cap_base", 0.35 * capy))
            Tc = self.add("min_torque", B.MinMax("min", 2), Te, capt)
        elif cp == "driveline_compliance":
            zt = U(rng, *P(cp, "zeta")); wn = min(U(rng, *P(cp, "wn_rad_s")), 0.9 * zt / g.h)
            Tc = self.add("shaft", B.TransferFcn2(wn=wn, zeta=zt), Te)
        if src == "engine_torque_map":
            if imp is not None:
                load = imp
            else:
                load = self.gain("coupling_drag", U(rng, 0.05, 0.4), self.add("slip", B.Sum("+-"), E, rpm_in))
            net = self.add("net_torque", B.Sum("+-"), Te, load)
            g.connect(eng_state, self.gain("inv_inertia", cJ, net))
        # to wheels
        Tw = self.add("torque_mult", B.Product("**"), Tc, rho)
        F = self.gain("to_force", 1 / wheel_r, Tw)
        if S["load"] == "wheel_slip_traction_limit":
            self.fam("wheel_slip_traction_limit")
            m = U(rng, *P("vehicle_longitudinal", "mass_kg"))
            F = self.add("limit", B.MinMax("min", 2), F, self.const("mu_mg", U(rng, *P("wheel_slip_traction_limit", "mu")) * m * 9.81))
        else:
            m = U(rng, *P("vehicle_longitudinal", "mass_kg"))
        # brake
        bk = brk
        if S["brake"] == "brake_system":
            self.fam("brake_system")
            bk = self.sat("max_torque", 0, U(rng, *P("brake_system", "max_torque_Nm")),
                          self.gain("brake_gain", U(rng, 2, 8),
                                    self.lag("hydraulic_lag", U(rng, *P("brake_system", "tau_s")), brk)))
        else:
            bk = self.gain("brake_gain", U(rng, 2, 8), brk)
        gate = self.sat("stop_gate", 0, 1, self.gain("gate_gain", 2.0, spd_ms))
        Fb = self.add("brake_force", B.Product("**"), self.gain("brake_to_force", U(rng, *P("vehicle_longitudinal", "brake_gain")) / wheel_r, bk), gate)
        # road load
        if S["load"] == "road_load":
            self.fam("road_load")
            c0 = U(rng, *P("road_load", "c0")); c2 = U(rng, *P("road_load", "c2")); gr = U(rng, *P("road_load", "grade_percent"))
            poly = self.add("poly", B.Fcn(c0=c0 + m * 9.81 * gr / 100.0, c1=U(rng, 0, 10), c2=c2), spd_ms)
            Fl = self.add("signed_load", B.Product("**"), poly, self.add("direction", B.Signum(), spd_ms))
        else:
            Fl = self.add("drag", B.Fcn(c1=U(rng, 2, 12), c2=U(rng, 0.2, 0.8)), spd_ms)
        net_f = self.add("net_force", B.Sum("+--"), F, Fb, Fl)
        g.connect(vst, self.gain("inv_mass", 1 / m, net_f))
        # outputs
        g.outport(self.nm("speed"), spd)
        g.outport(self.nm("rpm"), E)
        g.outport(self.nm("gear"), gear if gear is not None else self.const("gear_const", 1.0))
        return g

    def shift(self, kind, meas, t_in, n):
        rng, g = self.rng, self.g
        self.fam(kind)
        bps = np.sort(rng.uniform(10, 120, n - 1)) if n > 1 else np.array([])
        if kind == "shift_logic_statemachine":
            parts = [self.const("one", 1.0)]
            for k, b in enumerate(bps):
                margin = U(rng, 0.03, 0.2)
                parts.append(g.hysteresis(self.nm("state"), meas, float(b * (1 - margin)), float(b)))
            return self.add("selector", B.Sum("+" * len(parts)), *parts)
        if kind == "shift_logic_simple_comparator":
            parts = [self.const("one", 1.0)] + [self.add("cmp", B.RelOp(op=">"), meas, self.const("bp", float(b))) for b in bps]
            return self.add("count", B.Sum("+" * len(parts)), *parts)
        # lookup thresholds with gear memory
        prev = g.declare(self.nm("gear_prev"), B.UnitDelay(ic=1.0, h=g.h))
        rows = list(range(1, n + 1)) if n > 1 else [1, 2]
        th_ax = [0, 25, 50, 100.0]
        up = np.array([[min(120, b * (1 + 0.5 * t / 100)) for t in th_ax] for b in (list(bps) + [150.0] * 2)[:len(rows)]])
        dn = up * np.array([[U(rng, 0.6, 0.9)] * len(th_ax) for _ in rows])
        upt = self.add("up_table", B.Lookup2D(r=rows, c=th_ax, T=up.tolist()), prev, t_in)
        dnt = self.add("down_table", B.Lookup2D(r=rows, c=th_ax, T=dn.tolist()), prev, t_in)
        u_ = self.add("go_up", B.RelOp(op=">"), meas, upt)
        d_ = self.add("go_down", B.RelOp(op="<"), meas, dnt)
        new = self.sat("gear_sat", 1, n, self.add("gear_step", B.Sum("++-"), prev, u_, d_))
        g.connect(prev, new)
        return new


def draw_slots(rng):
    S = {k: v[int(rng.integers(len(v)))] for k, v in SLOTS.items() if k != "modifiers"}
    if S["gearbox"] in ("fixed_ratio_gearbox", "cvt_ratio_control"):
        S["shift"] = "none"
    elif S["shift"] == "none":
        S["shift"] = ["shift_logic_statemachine", "shift_logic_lookup_thresholds", "shift_logic_simple_comparator"][int(rng.integers(3))]
    k = int(rng.integers(0, 4))
    mods = list(rng.choice(SLOTS["modifiers"], size=k, replace=False))
    if "battery_power_limit" in mods and S["source"] != "electric_motor_drive":
        mods.remove("battery_power_limit")
    S["modifiers"] = [str(m) for m in mods]
    return S


def generate(seed: int, pi_aw: bool | None = None) -> Gen:
    """pi_aw: None = frozen assignment (pi_antiwindup(seed)); True/False forces the PI variant (pilot only)."""
    rng = np.random.default_rng(10_000_003 * 7 + seed)
    slots = draw_slots(rng)
    b = Builder(seed, slots, pi_aw)
    g = b.build()
    fams = sorted(set(b.fams) | {s for k, s in slots.items() if k not in ("modifiers",) and s != "none"})
    meta = {"n_blocks": len(g.nodes), "generator_version": GENERATOR_VERSION, "probe_nodes": b.probe}
    if slots["controller"] == "cruise_pi_controller":
        meta["pi_variant"] = "antiwindup" if b.pi_aw else "masked"
    return Gen(g, fams, slots, seed, meta)


def test_inputs(g: Graph, Bt: int, rng) -> np.ndarray:
    return make_inputs([rng.uniform(lo, hi, (Bt, n)) for (lo, hi), n in zip(INPUT_RANGES, N_CP)], g.stop)
