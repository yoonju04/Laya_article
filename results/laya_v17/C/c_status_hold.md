# Laya v17 C — status: 보류 (on hold)

Date: 2026-11-29, evening, America/Chicago (CST).  
This records C as **보류**, **not** "확보 불가". Nothing was installed, downloaded, or licensed. C1 is not started. C2 is not applied. No FReaK / Gurobi / CORA / Breach / YALMIP / AutoKoopman install until part A finishes.

The earlier presence check (`c0_availability.md`) still holds: those packages are not on the PC. This note adds (a) the MATLAB license type and toolbox entitlement, and (b) whether FReaK can use a MILP solver other than Gurobi.

## (a) MATLAB license type, and Optimization / Symbolic Math Toolbox

### What is on this PC (read-only)

- A short, separate MATLAB R2026b batch (`-batch`, then `exit`) was started only after a RAM-floor check (free 8926 MB, one existing MATLAB engine, 8926−2500 ≥ 4096). The R3 MATLAB engine was not used or stopped. After the query, the extra process exited.
- `license` returned **561273**.
- `C:\Program Files\MATLAB\R2026b\licenses\license_info.xml` has `<licmode>onlinelicensing</licmode>` (online licensing, not a local `license.dat` / network `SERVER` file). No `MLM_LICENSE_FILE` / `LM_LICENSE_FILE` / `MW_LICENSE_FILE` was set.
- `ver` on this install lists only MATLAB 26.2 (R2026b), MATLAB Copilot, Simulink, and Stateflow. The toolbox folders `toolbox\optim` and `toolbox\symbolic` are **absent** (already noted in C0). The products are not currently installed.
- `license('test', …)` (query only, no lasting checkout) returned **1** for both `Optimization_Toolbox` and `Symbolic_Toolbox`. The same query also returned 1 for MATLAB, SIMULINK, Stateflow, Global Optimization (`GADS_Toolbox`), Parallel Computing, Statistics, Signal Processing, Control, Fixed-Point, MATLAB Coder, and Simulink Coder (`Real-Time_Workshop`).

### Public evidence that 561273 is a Kookmin campus-wide license

- MathWorks TAH / campus portal: [국민대학교 MATLAB 및 Simulink 이용하기](https://kr.mathworks.com/academia/tah-portal/kookmin-university-561273.html), license number **561273** in the URL.
- Kookmin University IT office (정보통신처), English software page: MATLAB may be used on or off campus; installation should select license number **561273**; download is through the Kookmin MATLAB portal with a Kookmin email.  
  https://cms.kookmin.ac.kr/kist_new/infra/eng_software.do
- Kookmin student/faculty guide lists MathWorks as **“Standard & Full Suite” / Matlab**, for personal and university computers.
- MathWorks documents a Campus-Wide License as a **Total Headcount** license with **Academic** use, and publishes a Campus-Wide product list that includes **Optimization Toolbox** and **Symbolic Math Toolbox** under “Math and Optimization,” with new academic-eligible products added automatically.  
  https://www.mathworks.com/help/install/administer-campus-wide-license-option.html  
  https://www.mathworks.com/academia/campus/resources/campus-wide-license-products.html  
  https://www.mathworks.com/content/dam/mathworks/fact-sheet/campus-wide-license-products.pdf

### Westcliff

A public search of Westcliff University pages and MathWorks TAH portals found **no** published Westcliff MATLAB campus / TAH license number and no TAH portal page comparable to Kookmin’s 561273 portal. This PC’s live `license` number is Kookmin’s 561273, not a Westcliff identifier.

### Conclusion and certainty

- **License type on this PC:** Kookmin University **campus-wide / Total Academic Headcount (academic)** license **561273**, used via MathWorks online licensing. This is **high confidence**: the live `license` number matches the official Kookmin MathWorks portal and the university IT install instructions, and the activation mode is `onlinelicensing`.
- **Can Optimization Toolbox and Symbolic Math Toolbox be added at no extra license cost?** **Yes, under this campus license, at high confidence, but they are not installed and must not be installed until part A is finished.** Evidence: `license('test')` is already 1 for both products on this machine, and both names appear on MathWorks’ current Campus-Wide product list. “No extra cost” here means no additional MathWorks toolbox license purchase under the campus-wide entitlement; it does not authorise an install now.
- The unofficial “Standard & Full Suite” wording in the Kookmin handbook is consistent with a full campus-wide suite, but the decisive evidence is the license number plus `license('test')` plus the official product list.
- Westcliff public license coverage: **not established** from public sources; not the license in use on this PC.

## (b) FReaK and MILP solvers other than Gurobi

Source: public repo https://github.com/Abdu-Hekal/FReaK at commit `48d7ff03cde84be9bf8b8819fbf8fb76845ff583` (2024-07-17, `README.md` tip), cloned read-only on the box. Nothing from it was installed on the PC.

- **README.md, Prerequisites, line 35:** “We use Gurobi solver for backend optimization, **though other solvers may be used.**”
- **README.md, Installation, lines 55–57:** Symbolic Math Toolbox (for CORA) and Gurobi for MATLAB are listed as manual prerequisites; Gurobi “requires a license.”
- **core/@KF/KF.m, lines 187–205** (default optimiser options):

```matlab
solver = 'gurobi';  % gurobi, cplex, glpk
...
obj.solver.opts = sdpsettings('verbose', verb,'solver', solver, ...
    'gurobi.TimeLimit', timeLimit, ...
    'gurobi.MIPGap', gapLimit, ...
    ...
```

  The default YALMIP solver flag is `'gurobi'`. The in-line comment lists **`gurobi`, `cplex`, and `glpk`**. The remaining `sdpsettings` keys in this default are Gurobi-specific. The solver name is passed through YALMIP’s `'solver'` option, so in principle another YALMIP solver name can be substituted after construction by changing `obj.solver.opts`.
- **core/@KF/falsify.m, lines 340–348** (`getSolverGap`): special-cases only `"gurobi"` and `"cplex"`; any other solver, including one not named in the comment, falls through to `gap=0.1`.
- **setupKF.m, lines 60–61 and 191–211:** `setupGurobi()` is the only solver setup hook. It optionally checks `gurobi_cl` and `gurobi_setup`. There is no `intlinprog` setup.
- A search of the FReaK tree (`.m` / `.md`, excluding bundled F-16 sources) found **no occurrence of `intlinprog`**.

**YALMIP (not FReaK) and MATLAB `intlinprog`:** YALMIP documents that MATLAB Optimization Toolbox `intlinprog` is invoked with `sdpsettings('solver','intlinprog')` (https://yalmip.github.io/solver/intlinprog/). FReaK already calls `sdpsettings(...,'solver', solver)`, so pointing that flag at `'intlinprog'` is mechanically consistent with FReaK’s YALMIP use. It is **not** a documented or first-class FReaK option: it is absent from the source comment (`gurobi, cplex, glpk`), from `getSolverGap`, and from `setupKF`. Using it would also require Optimization Toolbox to be installed (entitled here, not installed) and would still need a trial after part A, because FReaK’s default options are Gurobi-keyed.

**Summary:** FReaK’s own docs and code support solvers other than Gurobi at the YALMIP `sdpsettings('solver', …)` layer; the solvers it actually names are Gurobi (default), CPLEX, and GLPK. MATLAB `intlinprog` is supported by YALMIP and could likely be wired in the same way, but FReaK does not mention or special-case it.

