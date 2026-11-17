"""2026-11-16: run_benchmark.py exits 3 (libcarla abort at interpreter shutdown) after a finished route.
A baseline whose results.json says Completed / Finished counts as complete whatever the exit code."""
import json
from pathlib import Path

from engine.carla_runner import results_completed


def _write(d: Path, status: str, entry: str = "Finished", steps: bool = True) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    (d / "results.json").write_text(json.dumps({"entry_status": entry,
                                                "_checkpoint": {"records": [{"status": status}]}}), encoding="utf-8")
    if steps:
        (d / "steps.jsonl").write_text('{"t": 0.0}\n', encoding="utf-8")
    return d


def test_completed_route_counts(tmp_path):
    assert results_completed(_write(tmp_path / "a", "Completed"))


def test_failed_or_partial_routes_do_not_count(tmp_path):
    assert not results_completed(_write(tmp_path / "b", "Failed"))                  # stop-after-fault / crash
    assert not results_completed(_write(tmp_path / "c", "Failed - Agent crashed"))
    assert not results_completed(_write(tmp_path / "d", "Completed", entry="Started"))
    assert not results_completed(_write(tmp_path / "e", "Completed", steps=False))  # no trace to grade with
    assert not results_completed(tmp_path / "missing")
    bad = tmp_path / "f"; bad.mkdir(); (bad / "results.json").write_text("{not json", encoding="utf-8")
    assert not results_completed(bad)
