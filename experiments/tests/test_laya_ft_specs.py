import numpy as np

from experiments.laya_ft import specs as S


def test_at_role_forms_blocked_by_role_not_name():
    G = lambda a, b, out, rel="<", op="G": dict(op=op, a=a, b=b, out=out, rel=rel)
    assert S.at_form_blocked([G(0, 25, 0)])                    # G[0,b](speed<c)  ~ AT1
    assert S.at_form_blocked([G(0, 12.5, 1)])                  # G[0,b](rpm<c)    ~ AT2
    assert S.at_form_blocked([G(0, 25, 1), G(0, 6.25, 0)])     # AT6 form
    assert not S.at_form_blocked([G(25, 50, 0)])
    assert not S.at_form_blocked([G(0, 25, 0, ">")])
    assert not S.at_form_blocked([G(0, 25, 1), G(0, 6.25, 0, ">", "F")])


def test_atom_margin_semantics():
    y = np.array([[0.0, 1.0, 2.0, 3.0, 4.0]])
    assert S.atom_margin(y, 1.0, "G", 1, 3, "<", 5)[0] == 2.0      # min(5 - y[1..3])
    assert S.atom_margin(y, 1.0, "G", 0, 4, ">", -1)[0] == 1.0
    assert S.atom_margin(y, 1.0, "F", 0, 2, ">", 1.5)[0] == 0.5


def test_spec_template_masks_numbers_and_names():
    t = S.spec_template("(G[0,25] (veh_speed < 41.2)) -> (F[25,50] (rpm > 3e3))")
    assert t == "(G[<c>,<c>] (<s1> < <c>)) -> (F[<c>,<c>] (<s2> > <c>))"
