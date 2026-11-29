"""Laya v17 integrated experiment (t561u). Results live under results/laya_v17/."""
FORBIDDEN_SPECS = (
    "AT6a", "AT6abc", "AT2", "AT52", "AT53", "CC2", "CC3", "CCx", "Track-C",
    "AT6a_ren", "AT6abc_ren",
)
SECTION4_SPECS = ("AT51", "AT54")  # label every result row "4절 사양"


def refuse_spec(spec: str) -> None:
    base = spec.split("_")[0] if spec.startswith(("AT", "CC")) else spec
    # allow AT51/AT54 and dwell/_ren variants; refuse AT6a, AT6abc, AT2, ...
    tokens = spec.replace("-", "_").split("_")
    head = tokens[0]
    if head in {"AT6a", "AT6abc", "AT2", "AT52", "AT53", "CC2", "CC3", "CCx"} or spec in FORBIDDEN_SPECS:
        raise ValueError(f"refusing forbidden spec {spec}")
    if "Track" in spec or "confirmation" in spec.lower():
        raise ValueError(f"refusing forbidden spec {spec}")
