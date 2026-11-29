# Laya v17 C0 — FReaK availability (check only; nothing installed)

Checked on the PC (DESKTOP-S045UOP) on 2026-11-29, America/Chicago, by filesystem / environment / import inspection only.
**No package was installed, downloaded, or licensed.**

## Source and licence (public web, earlier this session)
- Code: https://github.com/Abdu-Hekal/FReaK (public).
- LICENSE file on that repository: **MIT** (Copyright 2024 Stanley Bak, Sergiy Bogomolov, Abdelrahman Hekal, Niklas Kochdumper, Ethan Lew, Andrew Mata, Amir Rahmati).
- Also used in ARCH-COMP 2024/2025 falsification reports.

## Dependencies required by upstream README (not installed here)
- MATLAB; Breach; CORA v2022; YALMIP; Python >= 3.8; AutoKoopman (`pip install autokoopman`); Gurobi Optimization Toolbox (commercial licence); MATLAB Symbolic Math Toolbox.

## What is already present on this PC
- MATLAB R2026b at `C:\Program Files\MATLAB\R2026b`, on PATH.
- Installed MATLAB toolbox folders include Simulink, Stateflow, DSP, Simulink Design Verifier (`sldv`), Fixed-Point, Coder, Compiler, etc.
- Python 3.11, `.venv-bench`, and `.venv-laya-gpu` (used by the rest of v17).

## What is **missing** (C1 is blocked until 윤주 님 decides)
- **Gurobi**: no `GUROBI_HOME`, no `GRB_LICENSE_FILE`, no Gurobi directory under Program Files or the user profile, no `toolbox\gurobi`.
- **CORA** (including CORA2022): no directory of that name under the user profile, Documents, Downloads, Desktop, or `sil_bench` (depth 3).
- **Breach**: same, not present.
- **YALMIP**: same, not present.
- **AutoKoopman**: not installed in `.venv-bench`, `.venv-laya-gpu`, or system Python 3.11 (`importlib` / `pip show`).
- **Symbolic Math Toolbox**: `C:\Program Files\MATLAB\R2026b\toolbox\symbolic` does not exist.
- **Optimization Toolbox**: `toolbox\optim` does not exist (not a listed FReaK prerequisite, recorded for completeness).
- **FReaK itself**: no local clone found in those locations.

## Decision
C1 is **not started**. C2 is **not applied** (the parent instructed to wait on 윤주 님's decision rather than record a "not obtainable" close-out). Nothing will be downloaded or licensed unless she approves a specific install list.
