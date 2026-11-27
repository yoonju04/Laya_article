"""Merge split score files (e.g. seeds 6-10 + seeds 1-5) into one *_scores_all.json (dedupe by step_id)."""
import json, sys
from pathlib import Path

def main(out, *parts):
    docs = [json.loads(Path(p).read_text(encoding="utf-8")) for p in parts]
    seen, steps = set(), []
    for d in docs:
        for s in d["steps"]:
            if s["step_id"] not in seen:
                seen.add(s["step_id"]); steps.append(s)
    tv = [d.get("tokenization_verified", {}) for d in docs]
    merged = dict(protocol=docs[0].get("protocol"), checkpoint=docs[0].get("checkpoint"),
                  tokenization_verified=dict(
                      steps=sum(t.get("steps", 0) for t in tv), pairs=sum(t.get("pairs", 0) for t in tv),
                      max_state_tok=max(t.get("max_state_tok", 0) for t in tv), max_head_tok=max(t.get("max_head_tok", 0) for t in tv),
                      max_seq_tok=max(t.get("max_seq_tok", 0) for t in tv),
                      n_truncated=sum(t.get("n_truncated", 0) for t in tv), n_option_collapsed=sum(t.get("n_option_collapsed", 0) for t in tv),
                      n_option_capped_48=sum(t.get("n_option_capped_48", 0) for t in tv)),
                  elapsed_s=sum(d.get("elapsed_s", 0) for d in docs), n_steps=len(steps), merged_from=list(parts), steps=steps)
    Path(out).write_text(json.dumps(merged), encoding="utf-8")
    print(f"merged {len(steps)} steps -> {out}")

if __name__ == "__main__":
    main(sys.argv[1], *sys.argv[2:])
