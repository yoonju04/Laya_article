"""Record cross-car contrast matches inside the selected training set (documentation only; selection is fixed in
mixed_cases.py). For each minority-side pair (cruise+large, no-cruise+none) find majority-side pairs of the same cruise
presence with the same output-signal kind (speed-like / rpm-like / gear) and the same temporal form (G/F); report the
spec, interval and threshold differences."""
import json, re, sys
KIND = {"speed": "speed", "v_mph": "speed", "velocity": "speed", "veh_speed": "speed", "rpm": "rpm", "n_eng": "rpm",
        "engine_rpm": "rpm", "revs": "rpm", "gear": "gear", "step": "other"}


def parse(stl):
    m = re.match(r"([GF])\[([\d.]+),([\d.]+)\] \((\w+) ([<>]) ([-\d.e]+)\)", stl)
    return dict(form=m.group(1), a=float(m.group(2)), b=float(m.group(3)), sig=m.group(4), kind=KIND.get(m.group(4), "other"), op=m.group(5)) if m else None


S = json.load(open(sys.argv[1])); C = S["contrast_cases"]; out = []
for minority, majority in (("cruise=True|after=large effect", "cruise=True|after=no effect"),
                           ("cruise=False|after=no effect", "cruise=False|after=large effect")):
    for x in C[minority]:
        px = parse(x["stl"]); best = []
        for y in C[majority]:
            py = parse(y["stl"])
            if px and py and px["kind"] == py["kind"] and px["form"] == py["form"]:
                best.append(dict(pair=y["pair"], stl=y["stl"], same_op=px["op"] == py["op"],
                                 interval_diff="[%g,%g] vs [%g,%g]" % (px["a"], px["b"], py["a"], py["b"]), same_interval=(px["a"], px["b"]) == (py["a"], py["b"])))
        out.append(dict(cell=minority, pair=x["pair"], stl=x["stl"], matches=len(best),
                        exact_interval_and_op=[b["pair"] for b in best if b["same_interval"] and b["same_op"]], examples=best[:3]))
json.dump(out, open(sys.argv[2], "w"), indent=1)
for o in out:
    print(o["cell"][:30], o["pair"], o["stl"], "matches", o["matches"], "same interval+op:", o["exact_interval_and_op"], "| e.g.", [(e["pair"], e["stl"]) for e in o["examples"][:1]])
