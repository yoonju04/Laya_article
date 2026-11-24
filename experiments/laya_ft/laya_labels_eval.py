"""Evaluation-target entry point (user decision 2026-11-22 22:22 PST). Separate from training targets.

python -m experiments.laya_ft.laya_labels_eval predicate.npz EVAL_DIR/labels.json --seed 37

Same definition as laya_labels.labels() (Q1-Q7, Q7 cap included) on calibration / held-out systems, but:
  * refuses split == 'train' (training targets only via laya_labels.labels, which keeps its train-only guard);
  * refuses confirmation specs / systems (plan §1.1: AT6a, AT6abc and Track-C candidates AT2, AT52, AT53, CC2, CC3,
    CCx, including _thr / _ren variants); they are never computed or run here;
  * output is marked purpose='eval' and may only be written below a directory whose name starts with 'eval', never
    below a training-data directory (labels_batch*, train*, npz) and never over an existing file.
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np

from .laya_labels import _check, _compute

EVAL_SPLITS = ('calib', 'heldout')
CONFIRMATION = ('AT6A', 'AT6ABC', 'AT2', 'AT52', 'AT53', 'CC2', 'CC3', 'CCX')
TRAIN_DIR_RE = re.compile(r'^(labels_batch|train|npz)', re.I)


def _base(name):
    return re.sub(r'(_thr|_ren)+$', '', name.strip(), flags=re.I).upper()


def refuse_confirmation(meta):
    for k in ('system', 'spec'):
        if _base(meta[k]) in CONFIRMATION:
            raise ValueError(f'Confirmation spec/system {meta[k]!r} is refused for evaluation targets')


def eval_labels(data, seed):
    meta = {k: str(data[k].item()) for k in ('system', 'spec', 'predicate', 'role', 'split')}
    refuse_confirmation(meta)                       # before any computation
    if meta['split'] == 'train' or meta['split'] not in EVAL_SPLITS:
        raise ValueError(f'Evaluation targets need split in {EVAL_SPLITS}, got {meta["split"]!r}')
    meta, signals, x, y = _check(data)
    out = _compute(meta, signals, x, y, seed)
    out['purpose'] = 'eval'
    return out


def check_output(path: Path):
    parts = path.resolve().parent.parts
    if any(TRAIN_DIR_RE.match(p) for p in parts):
        raise ValueError(f'Refusing to write evaluation targets into a training-data directory: {path}')
    if not any(p.lower().startswith('eval') for p in parts):
        raise ValueError(f'Evaluation targets must go below a directory named eval*: {path}')


def write(result, path: Path):
    check_output(path)
    if result.get('purpose') != 'eval':
        raise ValueError('Only evaluation results can be written here')
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as handle:
        json.dump(result, handle, ensure_ascii=False, allow_nan=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--seed', type=int, required=True)
    args = parser.parse_args()
    check_output(args.output)
    with np.load(args.input, allow_pickle=False) as data:
        result = eval_labels(data, args.seed)
    write(result, args.output)
