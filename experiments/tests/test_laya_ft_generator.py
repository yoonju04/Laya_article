import numpy as np
from experiments.laya_ft.generator import generate, test_inputs as mk_inputs


def test_deterministic_and_parses(tmp_path):
    from experiments.sf.code_context import code_context
    a, b = generate(3), generate(3)
    assert a.graph.to_mdl() == b.graph.to_mdl()
    p = tmp_path / "m.mdl"; p.write_text(a.graph.to_mdl())
    assert "SYSTEM syn_00003" in code_context(p)
    U = mk_inputs(a.graph, 2, np.random.default_rng(0))
    assert np.allclose(a.graph.simulate(U), b.graph.simulate(U))
