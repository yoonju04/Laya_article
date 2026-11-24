# v3-acqopt run log (after tag acqopt-pre = 5f315f0)

- **15:58 PST.** Launched 6 PC lanes (AT6b and AT6c × seeds 1–10 / 11–20 / 21–30), out = `results\v3_acqopt\raw`,
  source_commit = 5f315f0.
- **16:00 PST.** PC free virtual memory fell to about 0.64 GB with 6 MATLAB engines (about 1.8 GB private each).
  - I reduced parallelism by stopping my own two "c" lanes (seeds 21–30) together with their python and MATLAB-engine
    children. Nothing else was touched.
  - Their partial seed-21 B1_cont files were renamed `*.jsonl.killed` (not used) and are rerun from scratch.
  - Free virtual memory after the stop: about 7.3 GB.
- Seeds 21–25 and 26–30 are queued per spec (`wait_lane_acqopt.ps1`). They start when that spec's lane a or b
  finishes, so at most 4 lanes run at once.
