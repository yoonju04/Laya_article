"""The generator + input distribution are frozen (research/laya_ft_plan.md §5). Any edit must bump the version
and the record, deliberately."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_generator_files_match_frozen_record():
    rec = json.loads((ROOT / "experiments/laya_ft/FROZEN_GENERATOR.json").read_text())
    for f, h in rec["files"].items():
        assert hashlib.sha256((ROOT / f).read_bytes()).hexdigest() == h, f
    from experiments.laya_ft.generator import GENERATOR_VERSION
    assert GENERATOR_VERSION == rec["generator_version"]
