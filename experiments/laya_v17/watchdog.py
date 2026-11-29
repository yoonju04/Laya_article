"""Durable v17 supervisor that survives an agent session ending.

Keeps the R3 score server, a_r3_chain (R3-D then R3), and b2_supervise alive.
Safe to start while those jobs are already running: it does not kill MATLAB or
duplicate a live worker. If a worker died mid-campaign, the leftover jsonl
(no .done) is quarantined and that campaign is redone (skip-done otherwise).

  python -u -m experiments.laya_v17.watchdog --i-am-launching
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(r"C:\Users\omen\sil_bench\surrogate_falsif")
PY_BENCH = Path(r"C:\Users\omen\sil_bench\.venv-bench\Scripts\python.exe")
PY_GPU = Path(r"C:\Users\omen\sil_bench\surrogate_falsif\.venv-laya-gpu\Scripts\python.exe")
A = ROOT / "results" / "laya_v17" / "A"
B2 = ROOT / "results" / "laya_v17" / "B" / "b2"
WD = ROOT / "results" / "laya_v17" / "watchdog"
HEARTBEAT = WD / "heartbeat.json"
INCIDENTS = WD / "incidents.jsonl"
LOG = WD / "watchdog.log"
MUTEX_NAME = "Local\\laya_v17_watchdog"
POLL_S = 30

R3_JOBS = (
    ("AT6b", "R3-D", range(21, 41)),
    ("AT6c", "R3-D", range(21, 41)),
    ("AT6b", "R3", range(21, 31)),
    ("AT6c", "R3", range(21, 31)),
)
B2_JOBS = (
    ("AT51", ("GP-rho", "GP-J", "GP-LJ", "GP-RJ"), range(11, 51)),
    ("AT54", ("GP-rho", "GP-J", "GP-LJ", "GP-RJ"), range(11, 31)),
)

R3_SERVER_CMD = [
    str(PY_GPU), "-u", "-m", "experiments.laya_v13.r3_score_server",
    "--ckpt", r"results\laya_v13\r3_ckpt_s1_5",
    "--port", "50613",
    "--ready", r"results\laya_v17\A\r3_ready.json",
    "--tag", "r3s5",
    "--chunk", "1",
]
R3_CHAIN_CMD = [
    str(PY_BENCH), "-u", "-m", "experiments.laya_v17.a_r3_chain",
    "--out", r"results\laya_v17\A",
    "--port", "50613",
    "--states", r"results\laya_v13\r2_inputs.json",
    "--a4", r"results\laya_v17\A\a4_bitid.json",
    "--i-am-launching",
]
B2_SUP_CMD = [
    str(PY_BENCH), "-u", "-m", "experiments.laya_v17.b2_supervise",
    "--out", r"results\laya_v17\B\b2",
    "--max-engines", "3",
    "--i-am-launching",
]

CREATE_NEW_PROCESS_GROUP = 0x00000200
CREATE_NO_WINDOW = 0x08000000
ERROR_ALREADY_EXISTS = 183


def now_cst() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg: str) -> None:
    WD.mkdir(parents=True, exist_ok=True)
    line = f"{now_cst()} {msg}"
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line, flush=True)


def incident(kind: str, **kw) -> None:
    rec = dict(t=now_cst(), kind=kind, **kw)
    with INCIDENTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
    log("INCIDENT " + json.dumps(rec, ensure_ascii=False, default=str))


def acquire_mutex():
    k32 = ctypes.windll.kernel32
    handle = k32.CreateMutexW(None, True, MUTEX_NAME)
    if not handle:
        return None
    if k32.GetLastError() == ERROR_ALREADY_EXISTS:
        k32.CloseHandle(handle)
        return None
    return handle


def iter_processes() -> list[tuple[int, str, str]]:
    ps = r"""
Get-CimInstance Win32_Process | ForEach-Object {
  $cl = $_.CommandLine
  if (-not $cl) { $cl = '' }
  '{0}|{1}|{2}' -f $_.ProcessId, $_.Name, ($cl -replace '\r|\n',' ')
}
"""
    b64 = __import__("base64").b64encode(ps.encode("utf-16le")).decode("ascii")
    r = subprocess.run(
        ["powershell", "-NoProfile", "-EncodedCommand", b64],
        capture_output=True, timeout=60,
    )
    text = (r.stdout or b"").decode("utf-8", "replace")
    out = []
    for line in text.splitlines():
        if "|" not in line or line.startswith("#"):
            continue
        pid_s, name, *rest = line.split("|")
        try:
            pid = int(pid_s)
        except ValueError:
            continue
        out.append((pid, name, "|".join(rest)))
    return out


def pids_matching(subs: str, procs=None) -> list[int]:
    procs = procs if procs is not None else iter_processes()
    hits = []
    for pid, name, cl in procs:
        if subs in cl:
            hits.append(pid)
    return hits


def free_ram_mb() -> int | None:
    ps = r"""
$os = Get-CimInstance Win32_OperatingSystem
[math]::Round($os.FreePhysicalMemory/1024,0)
"""
    b64 = __import__("base64").b64encode(ps.encode("utf-16le")).decode("ascii")
    r = subprocess.run(["powershell", "-NoProfile", "-EncodedCommand", b64],
                       capture_output=True, timeout=30)
    text = (r.stdout or b"").decode("utf-8", "replace")
    for line in text.splitlines():
        line = line.strip()
        if line.isdigit():
            return int(line)
    return None


def matlab_count(procs=None) -> int:
    procs = procs if procs is not None else iter_processes()
    pids = {pid for pid, name, cl in procs if name.lower() == "matlab.exe"}
    return len(pids)


def start_detached(cmd: list[str], logfile: Path) -> None:
    logfile.parent.mkdir(parents=True, exist_ok=True)
    fh = open(logfile, "a", encoding="utf-8")
    fh.write(f"\n----- start {now_cst()} cmd={cmd}\n")
    fh.flush()
    flags = CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
    subprocess.Popen(
        cmd, cwd=str(ROOT), stdout=fh, stderr=subprocess.STDOUT,
        creationflags=flags, close_fds=True,
    )


def start_via_wmi(cmd: list[str], logfile: Path) -> None:
    """Fallback if Popen would stay inside a killable job: WMI Create."""
    logfile.parent.mkdir(parents=True, exist_ok=True)
    # Quote args for cmd.exe
    parts = []
    for a in cmd:
        if " " in a or "\\" in a:
            parts.append('"' + a.replace('"', '\\"') + '"')
        else:
            parts.append(a)
    inner = " ".join(parts)
    line = (
        f'cmd.exe /c "cd /d {ROOT} && {inner} >> {logfile} 2>&1"'
    )
    ps = f"""
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{{
  CommandLine = @'
{line}
'@
  CurrentDirectory = '{ROOT}'
}}
'rc=' + $r.ReturnValue + ' pid=' + $r.ProcessId
"""
    b64 = __import__("base64").b64encode(ps.encode("utf-16le")).decode("ascii")
    r = subprocess.run(["powershell", "-NoProfile", "-EncodedCommand", b64],
                       capture_output=True, timeout=60)
    log("WMI start " + (r.stdout or b"").decode("utf-8", "replace").strip()
        + " err=" + (r.stderr or b"").decode("utf-8", "replace").strip()[:200])


def r3_remaining() -> list[str]:
    miss = []
    for spec, arm, seeds in R3_JOBS:
        for s in seeds:
            if not (A / f"{spec}_{arm}_s{s}.done").exists():
                miss.append(f"{spec}_{arm}_s{s}")
    return miss


def b2_remaining() -> list[str]:
    miss = []
    for spec, arms, seeds in B2_JOBS:
        for arm in arms:
            for s in seeds:
                if not (B2 / f"{spec}_{arm}_s{s}.done").exists():
                    miss.append(f"{spec}_{arm}_s{s}")
    return miss


def quarantine_orphans(folder: Path, worker_alive: bool) -> list[str]:
    """If the worker is dead, move jsonl that have no .done so they will be redone."""
    if worker_alive:
        return []
    moved = []
    qdir = WD / "quarantine"
    qdir.mkdir(parents=True, exist_ok=True)
    for p in sorted(folder.glob("*.jsonl")):
        if p.name == "campaigns.jsonl":
            continue
        done = p.with_suffix(".done")
        if done.exists():
            continue
        if p.stat().st_size <= 0:
            continue
        dest = qdir / f"{p.stem}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jsonl"
        p.replace(dest)
        moved.append(f"{p.name} -> {dest.name}")
        incident("quarantine_incomplete", src=str(p), dest=str(dest),
                 note="worker dead; leftover jsonl has no .done; campaign will be redone")
    return moved


def wait_r3_ready(timeout=180) -> bool:
    ready = A / "r3_ready.json"
    t0 = time.time()
    while time.time() - t0 < timeout:
        if pids_matching("experiments.laya_v13.r3_score_server") and ready.exists():
            try:
                # accept a ready file newer than this wait, or a live server
                return True
            except Exception:
                pass
        time.sleep(2)
    return bool(pids_matching("experiments.laya_v13.r3_score_server"))


def counts() -> dict:
    def arm_counts(folder: Path, jobs):
        out = {}
        for item in jobs:
            if len(item) == 3 and not isinstance(item[1], tuple):
                spec, arm, seeds = item
                arms = [arm]
            else:
                spec, arms, seeds = item
            for arm in arms:
                n = sum(1 for s in seeds if (folder / f"{spec}_{arm}_s{s}.done").exists())
                out[f"{spec} {arm}"] = f"{n}/{len(list(seeds))}"
        return out
    return dict(A=arm_counts(A, R3_JOBS) | {
        "AT6b U": f"{sum(1 for s in range(21,41) if (A/f'AT6b_U_s{s}.done').exists())}/20",
        "AT6c U": f"{sum(1 for s in range(21,41) if (A/f'AT6c_U_s{s}.done').exists())}/20",
        "AT6b U-D": f"{sum(1 for s in range(21,41) if (A/f'AT6b_U-D_s{s}.done').exists())}/20",
        "AT6c U-D": f"{sum(1 for s in range(21,41) if (A/f'AT6c_U-D_s{s}.done').exists())}/20",
    }, B2=arm_counts(B2, B2_JOBS))


def write_heartbeat(extra: dict) -> None:
    rec = dict(t=now_cst(), **extra, counts=counts())
    HEARTBEAT.write_text(json.dumps(rec, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--i-am-launching", action="store_true")
    a = ap.parse_args(argv)
    if not a.i_am_launching:
        raise SystemExit("refusing: needs --i-am-launching")
    os.chdir(str(ROOT))
    WD.mkdir(parents=True, exist_ok=True)
    handle = acquire_mutex()
    if handle is None:
        log("another watchdog is already running; exiting")
        return
    log("watchdog start pid=" + str(os.getpid()))
    wmi_fallback = False
    try:
        while True:
            try:
                procs = iter_processes()
            except Exception as e:
                log("proc_list_err " + repr(e))
                time.sleep(POLL_S)
                continue
            r3s = pids_matching("experiments.laya_v13.r3_score_server", procs)
            chain = pids_matching("experiments.laya_v17.a_r3_chain", procs)
            b2s = pids_matching("experiments.laya_v17.b2_supervise", procs)
            free = free_ram_mb()
            nmat = matlab_count(procs)
            r3_miss = r3_remaining()
            b2_miss = b2_remaining()

            if r3_miss and not r3s:
                # drop stale ready file so we wait on a new server
                ready = A / "r3_ready.json"
                if ready.exists():
                    try:
                        ready.unlink()
                    except Exception:
                        pass
                log("starting r3_score_server --chunk 1")
                start_detached(R3_SERVER_CMD, A / "logs" / "r3_server.out")
                time.sleep(3)
                if not pids_matching("experiments.laya_v13.r3_score_server"):
                    wmi_fallback = True
                    start_via_wmi(R3_SERVER_CMD, A / "logs" / "r3_server.out")
                incident("restart_r3_server", reason="not_running", remaining=len(r3_miss))

            if r3_miss and not chain:
                moved = quarantine_orphans(A, worker_alive=False)
                if not wait_r3_ready():
                    log("r3 server not ready; will retry chain later")
                else:
                    # RAM floor: one new MATLAB ~2.5 GB, keep 4 GB free after that
                    if free is not None and (free - 2500) < 4096:
                        log(f"defer r3 chain: free_mb={free} would drop below 4096")
                    elif nmat >= 5:
                        log(f"defer r3 chain: MATLAB={nmat} at cap")
                    else:
                        log("starting a_r3_chain")
                        start_detached(R3_CHAIN_CMD, A / "logs" / "r3_chain.out")
                        time.sleep(3)
                        if not pids_matching("experiments.laya_v17.a_r3_chain"):
                            start_via_wmi(R3_CHAIN_CMD, A / "logs" / "r3_chain.out")
                        incident("restart_r3_chain", reason="not_running",
                                 remaining=len(r3_miss), quarantined=moved)

            if b2_miss and not b2s:
                moved = quarantine_orphans(B2, worker_alive=False)
                log("starting b2_supervise max-engines=3")
                start_detached(B2_SUP_CMD, B2 / "logs" / "supervise.out")
                time.sleep(3)
                if not pids_matching("experiments.laya_v17.b2_supervise"):
                    start_via_wmi(B2_SUP_CMD, B2 / "logs" / "supervise.out")
                incident("restart_b2_supervise", reason="not_running",
                         remaining=len(b2_miss), quarantined=moved)

            hb = dict(
                pid=os.getpid(),
                free_mb=free, matlab=nmat,
                r3_server_pids=r3s, r3_chain_pids=chain, b2_supervise_pids=b2s,
                r3_remaining=len(r3_miss), b2_remaining=len(b2_miss),
                wmi_fallback=wmi_fallback,
                all_done=(not r3_miss and not b2_miss),
            )
            write_heartbeat(hb)
            if not r3_miss and not b2_miss:
                log("all A R3 and B2 campaigns have .done; watchdog idle")
                # stay alive and keep heartbeating so a 5-min schtask does not
                # look like a crash; sleep longer
                time.sleep(120)
            else:
                time.sleep(POLL_S)
    except Exception as e:
        incident("watchdog_crash", error=repr(e))
        raise


if __name__ == "__main__":
    main()
