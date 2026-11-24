import json

import numpy as np
import pytest

from experiments.laya_ft import laya_labels as L
from experiments.laya_ft import laya_labels_eval as E
from experiments.tests.test_laya_labels import data

F = lambda x, r: x[:, 0, 0, 2] + 0.5 * r.normal(size=300)


def test_training_guard_kept():
    for sp in ("calib", "heldout"):
        with pytest.raises(ValueError):
            L.labels(data(F, split=sp), seed=1)


def test_eval_refuses_train_and_unknown_split():
    for sp in ("train", "other"):
        with pytest.raises(ValueError):
            E.eval_labels(data(F, split=sp), seed=1)


def test_eval_matches_training_definition_and_is_marked():
    ev = E.eval_labels(data(F, split="heldout"), seed=3)
    tr = L.labels(data(F, split="train"), seed=3)
    assert ev["purpose"] == "eval" and "purpose" not in tr
    assert ev["questions"] == tr["questions"] and ev["scores"] == tr["scores"]


@pytest.mark.parametrize("name", ["AT6a", "at6abc", "AT6a_thr", "AT6abc_ren", "AT2", "AT52", "AT53", "CC2", "CC3", "CCx"])
def test_eval_refuses_confirmation_specs_before_computing(name, monkeypatch):
    called = []
    monkeypatch.setattr(E, "_compute", lambda *a, **k: called.append(1))
    d = data(F, split="heldout"); d["spec"] = np.array(name)
    with pytest.raises(ValueError, match="Confirmation"):
        E.eval_labels(d, seed=1)
    d = data(F, split="heldout"); d["system"] = np.array(name)
    with pytest.raises(ValueError, match="Confirmation"):
        E.eval_labels(d, seed=1)
    assert not called


def test_eval_allows_offline_pass_fail_specs_names():
    d = data(F, split="heldout"); d["spec"] = np.array("AT6b")      # AT6b/AT6c: offline pass/fail only (plan)
    assert E.eval_labels(d, seed=1)["purpose"] == "eval"


def test_eval_output_location_rules(tmp_path):
    res = E.eval_labels(data(F, split="calib"), seed=1)
    for bad in ["labels_batch1/x.json", "train/x.json", "eval/npz/x.json", "results/x.json"]:
        with pytest.raises(ValueError):
            E.write(res, tmp_path / bad)
    ok = tmp_path / "eval_round1" / "x.json"
    E.write(res, ok)
    assert json.loads(ok.read_text())["purpose"] == "eval"
    with pytest.raises(FileExistsError):
        E.write(res, ok)
    with pytest.raises(ValueError):
        E.write(L.labels(data(F), seed=1), tmp_path / "eval_round1" / "y.json")
