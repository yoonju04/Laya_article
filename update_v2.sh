#!/bin/bash
# extract a PC pull and rebuild summary, figures, cost, interpretation, report
set -e
cd /workspace/exp-sf
PY=/workspace/venv-bench/bin/python
$PY -c "import zipfile;zipfile.ZipFile('/tmp/pull.zip').extractall('.')"
$PY -m experiments.sf.summarize_v2 --raw results/raw/v2_main --b3 results/raw/v2_b3 --out results/summary_v2.csv > /tmp/sum.log 2>&1 || tail -5 /tmp/sum.log
cp results/summary_v2.csv results/summary.csv
$PY -m experiments.sf.figures_v2 --raw results/raw/v2_main --b3 results/raw/v2_b3 --out results/figures/v2 --gate results/gate/gate_table.csv > /tmp/fig.log 2>&1 || tail -3 /tmp/fig.log
$PY -m experiments.sf.cost_v2
$PY -m experiments.sf.interpret_v2 > /dev/null
$PY -m experiments.sf.report_v2
if [ -d results/raw/v2_ablation ]; then mkdir -p /tmp/abl && rm -rf /tmp/abl/* && cp -r results/raw/v2_ablation/* /tmp/abl/ && for sp in results/raw/v2_main/*/; do n=$(basename $sp); mkdir -p /tmp/abl/$n; cp $sp/O3_gp_laya_s* $sp/O1_gp_hcode_s* $sp/B1_gp_s* /tmp/abl/$n/ 2>/dev/null || true; done; $PY -m experiments.sf.summarize_v2 --raw /tmp/abl --out results/summary_v2_ablation.csv --refs O3_gp_laya,O1_gp_hcode,B1_gp > /dev/null 2>&1 || echo abl-sum-fail; $PY -m experiments.sf.report_v2; fi
