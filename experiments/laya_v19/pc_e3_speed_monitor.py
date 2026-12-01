"""v19 E3 speed monitor (PC, read-only; user t592u). Detached via Task Scheduler (sil_bench_laya_v19_E3_speed).

Every 60 s: reads results/laya_v19/E3/heartbeat.json (which training step is active) and the active log
(train_r7a.out / train_r7b.out), converts the last "epoch e/E step s" line to a global micro-step
((e-1)*ceil(items/micro_batch) + s; the trainer's step counter restarts each epoch), and keeps its own
(time, step) samples. Speed = steps/s over the trailing 5 min and 10 min of samples.

Alert rule: threshold from speed_monitor_config.json (default 2.5 steps/s, re-read every minute). When the
trailing-10-min speed AND the trailing-5-min speed are both below threshold (i.e. sustained > 10 min of
samples), writes results/laya_v19/E3/speed_alert.json (active=true, PST time, speeds, GPU state, nvidia-smi
process table, per-process dedicated GPU memory from Windows counters, AC power state) and appends to
speed_alerts.log. Refreshed every minute while active; on recovery active=false + cleared_t.
Heartbeat: speed_monitor_heartbeat.json. Exits when E3_DONE exists, the chain heartbeat says stopped, or the
chain pid is gone and its heartbeat is >15 min old. Never kills or starts anything else (own pid only).

  python -u -m experiments.laya_v19.pc_e3_speed_monitor --i-am-launching
"""
from __future__ import annotations

import argparse
import ctypes
import json
import math
import os
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(r"C:\Users\omen\sil_bench\surrogate_falsif")
OUT = ROOT / "results" / "laya_v19" / "E3"
CFG = OUT / "speed_monitor_config.json"
HB = OUT / "speed_monitor_heartbeat.json"
ALERT = OUT / "speed_alert.json"
ALOG = OUT / "speed_alerts.log"
PIDF = OUT / "speed_monitor.pid"
CREATE_NO_WINDOW = 0x08000000
LOGS = {"train_r7a": OUT / "train_r7a.out", "train_r7b": OUT / "train_r7b.out"}
STEP_RE = re.compile(r"^epoch (\d+)/(\d+) step (\d+) ")
ITEMS_RE = re.compile(r"^train items (\d+)")
MB_RE = re.compile(r"micro_batch (\d+) x grad_accum")


def now():
    return time.strftime("%Y-%m-%dT%H:%M:%S-08:00")  # box/PC clock is PST


def pid_alive(pid):
    if not pid:
        return False
    h = ctypes.windll.kernel32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong()
    ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code))
    ctypes.windll.kernel32.CloseHandle(h)
    return code.value == 259  # STILL_ACTIVE


def rjson(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def wjson(p, obj):
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def parse_log(p):
    """(global_step, epoch, n_epochs, per_epoch) or None before the first step line."""
    try:
        txt = p.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    items = mb = None
    last = None
    for line in txt.splitlines():
        if items is None and (m := ITEMS_RE.match(line)):
            items = int(m.group(1))
        if mb is None and (m := MB_RE.search(line)):
            mb = int(m.group(1))
        if m := STEP_RE.match(line):
            last = (int(m.group(1)), int(m.group(2)), int(m.group(3)))
    if last is None or not items or not mb:
        return None
    per = math.ceil(items / mb)
    e, ne, s = last
    return (e - 1) * per + s, e, ne, per


def run(cmd, timeout=30):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=CREATE_NO_WINDOW,
                           encoding="utf-8", errors="replace")
        return r.stdout.strip()
    except Exception as ex:  # noqa: BLE001
        return f"ERROR {ex!r}"


def gpu_snapshot():
    q = run(["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu,power.draw,enforced.power.limit,pstate,"
             "clocks_throttle_reasons.active", "--format=csv,noheader"])
    full = run(["nvidia-smi"])
    procs = full[full.find("Processes:"):] if "Processes:" in full else full
    ps = ("$n=@{}; Get-CimInstance Win32_Process | % { $n[[int]$_.ProcessId]=$_.Name }; "
          "(Get-Counter '\\GPU Process Memory(*)\\Dedicated Usage').CounterSamples | ? CookedValue -gt 10MB | "
          "sort CookedValue -desc | % { $p=[int]($_.InstanceName -replace '^pid_(\\d+)_.*','$1'); "
          "$l=($_.InstanceName -replace '^pid_\\d+_luid_(\\S+?)_phys.*','$1'); "
          "'{0}|{1}|{2}|{3}' -f $p,$n[$p],[int]($_.CookedValue/1MB),$l }")
    mem = []
    for line in run(["powershell", "-NoProfile", "-Command", ps], timeout=60).splitlines():
        f = line.split("|")
        if len(f) == 4:
            mem.append(dict(pid=f[0], name=f[1], dedicated_MB=f[2], adapter_luid=f[3]))
    acps = ("$b=Get-CimInstance -Namespace root\\wmi -ClassName BatteryStatus -EA SilentlyContinue | select -First 1; "
            "$c=(Get-CimInstance Win32_Battery | select -First 1).EstimatedChargeRemaining; "
            "'{0} {1}' -f $b.PowerOnline,$c")
    ac = run(["powershell", "-NoProfile", "-Command", acps]).split()
    return dict(gpu_query=q, nvidia_smi_processes=procs, gpu_process_memory=mem,
                ac_power_online=(ac[0] if ac else None), battery_pct=(ac[1] if len(ac) > 1 else None))


def rate(samples, t_now, window):
    old = [s for s in samples if s[0] <= t_now - window]
    if not old:
        return None
    t0, g0 = old[-1]
    t1, g1 = samples[-1]
    return (g1 - g0) / (t1 - t0) if t1 > t0 else None


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--i-am-launching", action="store_true"); a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing")
    old = rjson(PIDF)
    if old and old.get("pid") != os.getpid() and pid_alive(old.get("pid")):
        raise SystemExit(f"another monitor alive pid={old.get('pid')}")
    wjson(PIDF, dict(pid=os.getpid(), t=now()))
    if not CFG.exists():
        wjson(CFG, dict(threshold_steps_per_s=2.5, sustain_s=600, short_window_s=300))
    stage, samples, breach_since, alert = None, [], None, None
    while True:
        cfg = rjson(CFG) or {}
        thr = float(cfg.get("threshold_steps_per_s", 2.5)); sus = int(cfg.get("sustain_s", 600))
        short = int(cfg.get("short_window_s", 300))
        hb = rjson(OUT / "heartbeat.json") or {}
        t = time.time()
        if (OUT / "E3_DONE").exists() or hb.get("stopped"):
            wjson(HB, dict(t=now(), pid=os.getpid(), exiting=True, reason="E3_DONE" if (OUT / "E3_DONE").exists()
                           else f"chain stopped rc={hb.get('rc')}"))
            return
        try:
            hb_age = t - (OUT / "heartbeat.json").stat().st_mtime
        except OSError:
            hb_age = None
        if not pid_alive(hb.get("chain_pid")) and (hb_age is None or hb_age > 900):
            wjson(HB, dict(t=now(), pid=os.getpid(), exiting=True, reason="chain pid gone, heartbeat stale"))
            return
        st = hb.get("step")
        if st != stage:
            stage, samples, breach_since = st, [], None
        parsed = parse_log(LOGS[st]) if st in LOGS else None
        s5 = s10 = None
        if parsed:
            g = parsed[0]
            if not samples or g != samples[-1][1] or t - samples[-1][0] >= 50:
                samples.append((t, g))
            samples = [s for s in samples if s[0] >= t - 3600]
            s5, s10 = rate(samples, t, short), rate(samples, t, sus)
        below = s5 is not None and s5 < thr
        if below and breach_since is None:
            breach_since = t
        if not below:
            breach_since = None
        fire = below and s10 is not None and s10 < thr and breach_since is not None
        if fire:
            snap = gpu_snapshot()
            first = alert["first_alert_t"] if alert and alert.get("active") else now()
            n = (alert.get("alert_minutes", 0) + 1) if alert and alert.get("active") else 1
            alert = dict(active=True, t=now(), first_alert_t=first, alert_minutes=n, stage=st,
                         speed_5min=round(s5, 3), speed_10min=round(s10, 3), threshold=thr,
                         speed5_below_since=time.strftime("%Y-%m-%dT%H:%M:%S-08:00", time.localtime(breach_since)),
                         window_10min_start=time.strftime("%Y-%m-%dT%H:%M:%S-08:00", time.localtime(t - sus)), global_step=parsed[0], epoch=f"{parsed[1]}/{parsed[2]}",
                         steps_per_epoch=parsed[3], **snap)
            wjson(ALERT, alert)
            if n == 1:
                with ALOG.open("a", encoding="utf-8") as f:
                    f.write(f"{now()} ALERT {st} 5min={s5:.3f} 10min={s10:.3f} thr={thr} ac={snap['ac_power_online']}\n")
        elif alert and alert.get("active") and s5 is not None and not below:
            alert = dict(alert, active=False, cleared_t=now(), speed_5min_at_clear=round(s5, 3))
            wjson(ALERT, alert)
            with ALOG.open("a", encoding="utf-8") as f:
                f.write(f"{now()} CLEARED {st} 5min={s5:.3f}\n")
        wjson(HB, dict(t=now(), pid=os.getpid(), stage=st, global_step=(parsed[0] if parsed else None),
                       total_steps=(parsed[2] * parsed[3] if parsed else None),
                       speed_5min=(round(s5, 3) if s5 is not None else None),
                       speed_10min=(round(s10, 3) if s10 is not None else None),
                       threshold=thr, below_since=(time.strftime("%H:%M:%S", time.localtime(breach_since))
                                                   if breach_since else None),
                       alert_active=bool(alert and alert.get("active")), n_samples=len(samples)))
        time.sleep(60)


if __name__ == "__main__":
    main()
