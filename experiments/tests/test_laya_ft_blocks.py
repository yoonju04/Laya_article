import numpy as np
from experiments.laya_ft import blocks as B
from experiments.laya_ft.graph import Graph, make_inputs, H
from experiments.laya_ft.hand_graphs import throttle_chain, random_inputs


def _run(g, u, stop):
    U = np.array(u)[None, None, :]
    return g.simulate(U)[0]


def test_integrator_ramp():
    g = Graph("t", stop=1.0); a = g.inport("u1"); i = g.add("i", B.Integrator(), a); g.outport("y", i)
    y = _run(g, np.ones(101), 1.0)[0]
    assert abs(y[-1] - 1.0) < 1e-9 and y[0] == 0


def test_tf_step_euler():
    g = Graph("t", stop=3.0); a = g.inport("u1"); i = g.add("f", B.TransferFcn(K=2.0, tau=0.5), a); g.outport("y", i)
    y = _run(g, np.ones(301), 3.0)[0]
    assert abs(y[-1] - 2 * (1 - np.exp(-6))) < 0.02


def test_delay_and_unitdelay():
    g = Graph("t", stop=1.0); a = g.inport("u1")
    d = g.add("d", B.Delay(n=5, h=H), a); u = g.add("u", B.UnitDelay(h=H), a); g.outport("y1", d); g.outport("y2", u)
    x = np.arange(101.0); y = _run(g, x, 1.0)
    assert np.allclose(y[0, 5:], x[:-5]) and np.allclose(y[1, 1:], x[:-1])


def test_hysteresis():
    g = Graph("t", stop=1.0); a = g.inport("u1"); s = g.hysteresis("h", a, 0.3, 0.7); g.outport("y", s)
    x = np.concatenate([np.linspace(0, 1, 40), np.linspace(1, 0, 40), np.zeros(21)])
    y = _run(g, x, 1.0)[0]
    up = np.argmax(y > 0.5); dn = up + np.argmax(y[up:] < 0.5)
    assert x[up] > 0.7 >= x[up - 1] and x[dn] < 0.3 <= x[dn - 1] and (y[up:dn] == 1).all()


def test_lookups_clip():
    g = Graph("t", stop=0.02); a = g.inport("u1"); b = g.inport("u2")
    l1 = g.add("l1", B.Lookup1D(x=[0, 1, 2], y=[0, 10, 0]), a)
    l2 = g.add("l2", B.Lookup2D(r=[0, 1], c=[0, 1], T=[[0, 1], [2, 3]]), a, b)
    g.outport("y1", l1); g.outport("y2", l2)
    U = np.array([[[0.5, 5.0, -3.0], [0.5, 0.5, 0.5]]])
    Y = g.simulate(U)[0]
    assert np.allclose(Y[0], [5, 0, 0]) and np.allclose(Y[1], [1.5, 2.5, 0.5])


def test_misc_blocks_and_algebraic_loop():
    g = Graph("t", stop=0.01); a = g.inport("u1"); b = g.inport("u2")
    s = g.add("s", B.Sum("+-"), a, b); p = g.add("p", B.Product("*/"), a, b)
    m = g.add("m", B.MinMax("max", 2), a, b); sa = g.add("sa", B.Saturation(lo=0, hi=1), s)
    g.outport("o1", s); g.outport("o2", p); g.outport("o3", m); g.outport("o4", sa)
    Y = g.simulate(np.array([[[4.0, 4.0], [2.0, 2.0]]]))[0]
    assert np.allclose(Y[:, 0], [2, 2, 4, 1])
    g2 = Graph("loop"); a = g2.inport("u1"); g2.nodes["x"] = B.Gain(k=1.0); g2.src["x"] = ["y"]
    g2.nodes["y"] = B.Gain(k=1.0); g2.src["y"] = ["x"]
    try:
        g2._order(); assert False
    except ValueError:
        pass


def test_hand_chain_deterministic_batch():
    g = throttle_chain(); U = random_inputs(4, np.random.default_rng(1))
    Y = g.simulate(U); Y1 = g.simulate(U[1:2])
    assert np.allclose(Y[1], Y1[0]) and np.isfinite(Y).all()


def test_mdl_parses_with_exporter(tmp_path):
    from experiments.sf.code_context import code_context
    p = tmp_path / "m.mdl"; p.write_text(throttle_chain().to_mdl())
    t = code_context(p)
    for k in ("[Lookup2D]", "[TransferFcn]", "[Integrator]", "[Switch]", "[Delay]", "u1:1 -> tq_map:1"):
        assert k in t
