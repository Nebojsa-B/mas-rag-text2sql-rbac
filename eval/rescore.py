"""Score an existing run again, without asking the model.

    python eval/rescore.py eval/runs/<file>.jsonl

Re-executes the SQL stored in the run under each user's role and compares it
with the current reference answers (questions.json) and comparison rules.
Use it after a reference answer or the comparison was corrected, so that the
correction applies to old runs too.  Writes <file>.rescored.jsonl and
.rescored.summary.json next to the original; the original is not changed.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from db import Database
from llm import Reply
from run_eval import evaluate_item, print_summary, summarize

HERE = Path(__file__).resolve().parent


class Replay:
    """A 'model' that repeats the answers recorded in the run."""
    def __init__(self, records):
        self.by_id = {r["id"]: r for r in records}
        self.name = records[0].get("model", "replay") if records else "replay"

    def chat(self, system, user, item=None):
        r = self.by_id[item["id"]]
        return Reply(r.get("answer", ""), r.get("llm_ms") or 0.0,
                     r.get("prompt_tokens"), r.get("output_tokens"))


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    src = Path(sys.argv[1])
    old = [json.loads(l) for l in src.read_text(encoding="utf-8").splitlines() if l.strip()]
    qfile = "questions_test.json" if old and old[0].get("set") == "test" else "questions.json"
    items = {q["id"]: q for q in json.loads((HERE / qfile).read_text(encoding="utf-8"))}
    client, db, gold = Replay(old), Database(), {}
    new = []
    for r in old:
        if "llm_error" in r or r["id"] not in items:
            new.append(r)
            continue
        rec = evaluate_item(items[r["id"]], lambda q: ("", "", {}), client, db, gold)
        for k in ("retrieved", "table_recall"):
            if k in r:
                rec[k] = r[k]
        rec.update(approach=r.get("approach"), model=r.get("model"))
        if r.get("correct") is not None and rec.get("correct") != r.get("correct"):
            print(f"{r['id']}: correct {r['correct']} -> {rec['correct']}")
        new.append(rec)
    out = src.with_name(src.stem + ".rescored.jsonl")
    out.write_text("".join(json.dumps(x, ensure_ascii=False, default=str) + "\n" for x in new),
                   encoding="utf-8")
    summary = summarize(new)
    summary.update(approach=old[0].get("approach"), model=client.name, file=out.name)
    out.with_suffix(".summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2),
                                                encoding="utf-8")
    print_summary(summary, f"{summary['approach']} / {client.name} (rescored)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
