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
