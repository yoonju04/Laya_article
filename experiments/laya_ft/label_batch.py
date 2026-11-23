"""First synthetic label batch (research/laya_ft_labels_batch1.md).

  python -m experiments.laya_ft.label_batch CORPUS_DIR PARITY_SELECTION OUT_DIR NPZ_DIR [--n 50]

Synthetic corpus only (accepted syn_* models of sim_corpus500, regenerated from their seed with generator.py and
checked byte-identical to the stored .mdl). Python simulator only (Simulink parity not yet run). No AT, CC or other
real / confirmation system is loaded. Per model: 300 scrambled-Sobol inputs -> simulate -> PCHIP feature map
[300, 2, 15, 4] (experiments/sf/v4_features.map_features) -> up to 4 template specs (specs.py) -> per atomic
predicate a laya_labels.py target. Margins exist only inside the NPZ / label targets; nothing here renders Laya input.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import warnings
import zlib
from collections import Counter
from pathlib import Path

import networkx as nx
import numpy as np
from scipy.stats import qmc

from ..sf.v4_features import map_features
from . import laya_labels as L
from . import specs as S
from .generator import GENERATOR_VERSION, INPUT_RANGES, N_CP, SOBOL_SEED0, design, generate
from .graph import make_inputs

SPLIT_SEED, BATCH_SEED, SPEC_SEED0 = 20261122, 20261123, 41000
SPLIT_FRAC = (0.8, 0.1, 0.1)
ROUND_ID = "labels_batch1"
FORBIDDEN = ("autotrans", "sldemo", "cars", "at6", "arch")


def splits(seeds):
    p = np.random.default_rng(SPLIT_SEED).permutation(sorted(seeds))
    n1, n2 = int(round(SPLIT_FRAC[0] * len(p))), int(round((SPLIT_FRAC[0] + SPLIT_FRAC[1]) * len(p)))
    return {int(s): ("train" if i < n1 else "calib" if i < n2 else "heldout") for i, s in enumerate(p)}


def struct_hash(g):
    G = nx.DiGraph()
    for n, b in g.nodes.items():
        G.add_node(n, label=b.mdl_type())
    for n, srcs in g.src.items():
        for i, s in enumerate(srcs):
            G.add_edge(s, n, label=f"1->{i + 1}")
    return nx.weisfeiler_lehman_graph_hash(G, node_attr="label", edge_attr="label", iterations=3)


def traj_hashes(cps, Y):
    hs = []
    for i in range(Y.shape[0]):
        a = np.round(np.concatenate([c[i] for c in cps]), 6).astype(np.float32).tobytes()
        b = np.round(Y[i], 6).astype(np.float32).tobytes()
        hs.append(hashlib.sha256(a + b).hexdigest())
    return hs, hashlib.sha256("".join(sorted(hs)).encode()).hexdigest()


def run_model(row, split, npz_dir: Path):
    seed, name = row["seed"], row["model"]
    assert name.startswith("syn_") and not any(f in name.lower() for f in FORBIDDEN), name
    Gm = generate(seed); g = Gm.graph
    assert g.name == name
    Uu, cps = design(seed)                 # frozen input distribution (generator.design)
    sig = [(nm, lo, hi, k) for nm, (lo, hi), k in zip(g.inports, INPUT_RANGES, N_CP)]
    Y = g.simulate(make_inputs(cps, g.stop, g.h))
    if not np.isfinite(Y).all():
        return None, dict(model=name, error="nonfinite")
    X = map_features(sig, g.stop, Uu).reshape(L.N_RUNS, len(sig), 15, 4)
    hs, root = traj_hashes(cps, Y)
    ids = np.array([f"{name}:sobol{SOBOL_SEED0 + seed}:{i:03d}" for i in range(L.N_RUNS)])
    specs, n_blocked = S.draw_specs(Y, g.h, g.stop, list(g.outports), np.random.default_rng(SPEC_SEED0 + seed))
    out = []
    for sp in specs:
        for p, m in zip(sp["predicates"], sp["margins"]):
            f = npz_dir / f"{name}.{sp['spec']}.{p['predicate']}.npz"
            np.savez(f, features=X, atomic_margin=m, feature_run_ids=ids, margin_run_ids=ids,
                     signals=np.array(g.inports), system=np.array(name), spec=np.array(sp["spec"]),
                     predicate=np.array(p["predicate"]), role=np.array(p["role"]), split=np.array(split))
            lseed = zlib.crc32(f"{name}|{sp['spec']}|{p['predicate']}".encode()) & 0x7FFFFFFF
            with np.load(f, allow_pickle=False) as d:
                lab = L.labels(d, lseed)
            lab.update(stl=sp["stl"], template=sp["template"], predicate_text=p["text"], output=p["output"],
                       output_role=p["output_role"], op=p["op"], rel=p["rel"], T=g.stop,
                       violation_rate=sp["violation_rate"], families=Gm.families, slots=Gm.slots)
            out.append(lab)
    rec = dict(round_id=ROUND_ID, generator_version=GENERATOR_VERSION, pi_variant=Gm.meta.get("pi_variant"), system_id=name, source="synthetic", seed=seed, split=split,
               model_file_sha256=hashlib.sha256(g.to_mdl().encode()).hexdigest(), model_text_sha256=None,
               model_text_note="encoder (exp-laya-ft-enc) not merged; filled at row building",
               model_struct_hash=struct_hash(g), networkx=nx.__version__, at_similarity=row["struct"],
               at_name_score=row["name_score"], at_similarity_threshold=dict(struct=0.80, name=0.30),
               specs=[dict(spec=s["spec"], stl=s["stl"], template=s["template"], spec_sha256=s["spec_sha256"],
                           spec_template_sha256=s["spec_template_sha256"]) for s in specs],
               n_specs_blocked_at_form=n_blocked, traj_set_root=root, n_traj=len(hs),
               label_sha256=hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest(),
               blocked=False, block_reason=None)
    return out, rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus"); ap.add_argument("parity_selection"); ap.add_argument("out"); ap.add_argument("npz")
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--round", default="labels_batch1")
    ap.add_argument("--seeds-from", help="manifest.json of an earlier round: label exactly those systems")
    a = ap.parse_args()
    global ROUND_ID
    ROUND_ID = a.round
    corpus, out, npz = Path(a.corpus), Path(a.out), Path(a.npz)
    out.mkdir(parents=True, exist_ok=True); npz.mkdir(parents=True, exist_ok=True); (out / "leakage").mkdir(exist_ok=True)
    rows = [json.loads(l) for l in (corpus / "scores.jsonl").read_text().splitlines()]
    acc = {r["seed"]: r for r in rows if r["accepted"] and not r["exclude"]}
    for r in acc.values():          # stored .mdl == regenerated .mdl
        assert (corpus / "accepted" / f"{r['model']}.mdl").read_text() == generate(r["seed"]).graph.to_mdl(), r["model"]
    sp = splits(acc)
    par = [r["seed"] for r in json.loads(Path(a.parity_selection).read_text())]
    batch = [s for s in par if sp.get(s) == "train"]
    rest = sorted(s for s in acc if sp[s] == "train" and s not in batch)
    fill = np.random.default_rng(BATCH_SEED).choice(rest, size=max(0, a.n - len(batch)), replace=False).tolist()
    batch = (batch + [int(s) for s in fill])[:a.n]
    if a.seeds_from:
        prev = [int(x["system_id"][4:]) for x in json.loads(Path(a.seeds_from).read_text())["systems"]]
        missing = [s for s in prev if s not in acc or sp[s] != "train"]
        if missing:
            print("not accepted / not train any more:", missing)
        batch = [s for s in prev if s in acc and sp[s] == "train"]
    (out / "splits.json").write_text(json.dumps(dict(seed=SPLIT_SEED, frac=SPLIT_FRAC,
        counts=Counter(sp.values()), split={acc[s]["model"]: v for s, v in sorted(sp.items())}), indent=0))
    labs, recs = [], []
    for s in batch:
        lab, rec = run_model(acc[s], sp[s], npz)
        if lab is None:
            print("skip", rec); continue
        labs += lab; recs.append(rec)
        (out / "leakage" / f"{rec['system_id']}.json").write_text(json.dumps(rec, indent=1))
        print(rec["system_id"], "specs", len(rec["specs"]), "preds", len(lab), "q7", sum(
            1 for x in lab for q in x["questions"] if q["question"] == "Q7"), flush=True)
    with gzip.open(out / "labels.jsonl.gz", "wt", encoding="utf-8") as fh:
        for x in labs:
            fh.write(json.dumps(x, allow_nan=False) + "\n")
    (out / "leakage" / "manifest.json").write_text(json.dumps(dict(round_id=ROUND_ID, generator_version=GENERATOR_VERSION, systems=[
        dict(system_id=r["system_id"], model_file_sha256=r["model_file_sha256"], model_struct_hash=r["model_struct_hash"],
             traj_set_root=r["traj_set_root"], label_sha256=r["label_sha256"]) for r in recs],
        batch=dict(n=len(recs), parity_overlap=len([s for s in par if sp.get(s) == "train"]), batch_seed=BATCH_SEED),
        blocklist_note="blocklist.json (plan §1.3) not yet built; enforced here: synthetic syn_* only, accepted by "
                       "at_similarity, AT role-form spec block (specs.py)"), indent=1))


if __name__ == "__main__":
    main()
