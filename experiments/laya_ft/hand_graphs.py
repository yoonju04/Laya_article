"""Hand-built graphs exercising every block type (library unit tests + parity test seeds)."""
import numpy as np
from . import blocks as B
from .graph import Graph, H


def throttle_chain(name="hand_chain", stop=50.0):
    """throttle -> torque lookup -> lag -> integrator(speed); brake via gain; rpm = f(speed) via 2-D lookup;
    gear via hysteresis on speed; with delay, saturation, min/max, product, abs."""
    g = Graph(name, stop=stop)
    th, br = g.inport("u1"), g.inport("u2")
    tq = g.add("tq_map", B.Lookup1D(x=[0, 25, 50, 75, 100], y=[0, 60, 110, 140, 150]), th)
    lag = g.add("lag", B.TransferFcn(K=1.0, tau=0.3), tq)
    dly = g.add("dly", B.Delay(n=20, h=H), lag)
    bk = g.add("bk_gain", B.Gain(k=0.2), br)
    net = g.add("net", B.Sum("+-"), dly, bk)
    sat = g.add("sat", B.Saturation(lo=-50.0, hi=140.0), net)
    acc = g.add("acc", B.Gain(k=0.05), sat)
    spd = g.add("speed", B.Integrator(ic=0.0), acc)
    spd_pos = g.add("speed_pos", B.MinMax("max", 2), spd, g.add("zero", B.Constant(value=0.0)))
    gear = g.hysteresis("gear_up", spd_pos, 18.0, 22.0)
    rr = g.add("ratio", B.Lookup2D(r=[0, 40, 80], c=[0, 1], T=[[3.0, 2.0], [2.5, 1.5], [2.0, 1.0]]), spd_pos, gear)
    rpm = g.add("rpm_raw", B.Product("**"), spd_pos, rr)
    rpm_s = g.add("rpm_s", B.Gain(k=40.0), rpm)
    ab = g.add("abs_net", B.Abs(), net)
    g.add("ab_s", B.Gain(k=1.0), ab)
    g.add("unitd", B.UnitDelay(h=H), rpm_s)
    g.outport("speed_out", spd_pos)
    g.outport("rpm_out", rpm_s)
    g.outport("gear_out", gear)
    return g


def random_inputs(Bt, rng, stop=50.0):
    from .graph import make_inputs
    return make_inputs([rng.uniform(0, 100, (Bt, 7)), rng.uniform(0, 325, (Bt, 3))], stop)
