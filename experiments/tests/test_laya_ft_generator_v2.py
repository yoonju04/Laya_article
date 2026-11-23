"""Generator v2 (frozen 2026-11-22): PI anti-windup variant, both variants kept, brake-zero half of the runs."""
import numpy as np

from experiments.laya_ft import generator as G
from experiments.laya_ft.graph import make_inputs

PI_SEEDS = [s for s in range(80) if G.generate(s).slots["controller"] == "cruise_pi_controller"]


def test_both_pi_variants_present_and_deterministic():
    v = [G.generate(s).meta["pi_variant"] for s in PI_SEEDS]
    assert "masked" in v and "antiwindup" in v
    assert v == [G.generate(s).meta["pi_variant"] for s in PI_SEEDS]
    assert all(G.pi_antiwindup(s) == (G.generate(s).meta["pi_variant"] == "antiwindup") for s in PI_SEEDS)


def test_antiwindup_adds_only_aw_blocks():
    for s in PI_SEEDS[:6]:
        a, b = G.generate(s, pi_aw=False).graph, G.generate(s, pi_aw=True).graph
        extra = set(b.nodes) - set(a.nodes)
        assert set(a.nodes) <= set(b.nodes) and len(extra) == 3 and all("_aw_" in n for n in extra)
        assert all(a.nodes[n].p == b.nodes[n].p for n in a.nodes)


def test_antiwindup_releases_saturated_integrator():
    # syn_00209 (pilot): masked command stays at 100 for the whole run; with anti-windup it comes off saturation
    _, cps = G.design(209, n=8)
    frac = {}
    for aw in (False, True):
        Gm = G.generate(209, pi_aw=aw); g = Gm.graph; pn = Gm.meta["probe_nodes"]
        _, P = g.simulate(make_inputs(cps, g.stop, g.h), probe=[pn["cmd"]])
        frac[aw] = float((P[pn["cmd"]] >= 100 - 1e-9).mean())
    assert frac[False] == 1.0 and frac[True] < 0.9


def test_non_pi_models_unaffected_by_variant_flag():
    s = next(s for s in range(80) if G.generate(s).slots["controller"] != "cruise_pi_controller")
    assert G.generate(s, pi_aw=True).graph.to_mdl() == G.generate(s, pi_aw=False).graph.to_mdl()


def test_brake_zero_exactly_half_and_design_frozen():
    z = G.brake_zero_runs(300)
    assert z.sum() == 150 and z[:150].all() and not z[150:].any()
    U, cps = G.design(7)
    assert U.shape == (300, 10) and np.all(U[z, 7:] == 0) and np.all(cps[1][z] == 0)
    assert (cps[1][~z] > 0).all()
    U2, _ = G.design(7)
    assert np.array_equal(U, U2)
    assert G.GENERATOR_VERSION == "v2.1"


def test_brake_zero_assignment_not_confounded_with_throttle_features():
    from scipy.stats import spearmanr
    from experiments.sf.v4_features import map_features
    z = G.brake_zero_runs(300).astype(float)
    for seed in (3, 209):
        U, _ = G.design(seed)
        F = map_features([("t", 0, 100, 7)], 50.0, U[:, :7])
        assert max(abs(spearmanr(z, F[:, j])[0]) for j in range(60)) < 0.15


def test_mdl_declares_port_counts_v2_1():
    """v2.1 exporter fix: every block declares Ports [nin, nout] so Simulink keeps multi-input MinMax lines."""
    import re
    from experiments.laya_ft.generator import generate
    for seed in (177, 210, 351):
        g = generate(seed).graph
        txt = g.to_mdl()
        assert "BooleanDataType\t  off" in txt and 'OutDataTypeStr\t\t      "double"' not in txt
        blocks = re.findall(r'Block \{\n(.*?)\n    \}', txt, re.S)
        assert blocks and all("Ports" in b for b in blocks)
        for b in blocks:
            if "BlockType\t\t      MinMax" in b:
                n = int(re.search(r'Inputs\t\t      "(\d+)"', b).group(1))
                assert re.search(rf'Ports\t\t      \[{n}, 1\]', b)
