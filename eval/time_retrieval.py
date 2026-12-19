"""Measure how long building the prompt takes for every question and approach.

    python eval/time_retrieval.py              # development set -> eval/runs/retrieval_time.json
    python eval/time_retrieval.py --set test   # test set (same file; ids differ between the sets)

The experiment runs (run_eval.py) time the model call and the query, but not
the step before them: for rag and rag_role the question is turned into a
vector (bge-m3 through Ollama) and the most similar documents are looked up
in PostgreSQL (pgvector).
This script times exactly that step, with the same code the runs use
(approaches.APPROACHES), so analyze.py can report
    total time = retrieval + model + query.

Measured separately from the runs, with only the embedding model loaded.
A few warm-up questions first load bge-m3 into memory; they are not counted.
Takes about a minute.  Needs Ollama, the database and the knowledge base
(python eval/rag/rag.py build).
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from approaches import APPROACHES, GROUPS, retriever  # noqa: E402

OUT = HERE / "runs" / "retrieval_time.json"
TIMED = GROUPS["A"] + GROUPS["B"]
WARMUP = 3


def main() -> int:
    qfile = "questions_test.json" if "--set" in sys.argv and "test" in sys.argv else "questions.json"
    items = json.loads((HERE / qfile).read_text(encoding="utf-8"))
    r = retriever()

    # time the embedding call on its own, inside the normal search
    embed_ms = []
    original = r.embedder.embed

    def timed_embed(texts):
        t0 = time.perf_counter()
        out = original(texts)
        embed_ms.append((time.perf_counter() - t0) * 1000)
        return out

    for q in items[:WARMUP]:
        APPROACHES["rag"](q)
    r.embedder.embed = timed_embed

    per_item = {}
    for n, q in enumerate(items, 1):
        rec = {}
        for a in TIMED:
            embed_ms.clear()
            t0 = time.perf_counter()
            APPROACHES[a](q)
            rec[a] = round((time.perf_counter() - t0) * 1000, 2)
            if a == "rag":
                rec["embed"] = round(sum(embed_ms), 2)
        per_item[q["id"]] = rec
        print(f"\r[{n:3d}/{len(items)}] {q['id']}", end="", flush=True)
    print()

    OUT.parent.mkdir(exist_ok=True)
    merged = json.loads(OUT.read_text(encoding="utf-8"))["items"] if OUT.exists() else {}
    merged.update(per_item)
    OUT.write_text(json.dumps({
        "embedder": r.embedder.name,
        "created": time.strftime("%Y-%m-%d %H:%M"),
        "note": "prompt-building time per question in ms (retrieval for the rag* approaches); "
                "'embed' = the embedding call alone, measured inside the rag search",
        "items": merged,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    def med(key):
        return statistics.median(v[key] for v in per_item.values())
    print(f"embedder {r.embedder.name}, {len(per_item)} questions, median:")
    print("  " + "   ".join(f"{a} {med(a):.1f} ms" for a in TIMED) + f"   (embedding alone {med('embed'):.1f} ms)")
    print(f"-> {OUT.relative_to(HERE.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
