"""Filter an R3 training JSONL by meta.spec, keeping paired 2-row blocks (v13 Appendix A.2)."""
import json
import sys
from pathlib import Path

src, dst, spec = sys.argv[1], sys.argv[2], sys.argv[3]
lines = [l for l in Path(src).read_text(encoding="utf-8").splitlines() if l.strip()]
assert len(lines) % 2 == 0
out = []
for i in range(0, len(lines), 2):
    a, b = json.loads(lines[i]), json.loads(lines[i + 1])
    assert a["meta"]["step_id"] == b["meta"]["step_id"] and a["meta"]["cand_a"] == b["meta"]["cand_b"]
    if a["meta"]["spec"] == spec:
        out += [lines[i], lines[i + 1]]
Path(dst).write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"{spec}: {len(out)} rows -> {dst}")
