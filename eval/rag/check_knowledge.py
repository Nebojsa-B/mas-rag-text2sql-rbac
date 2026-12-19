"""Check the RAG knowledge base before building the index.

    python eval/rag/check_knowledge.py

  - every example SQL runs (as admin) and returns data,
  - no example question is a near copy of a test question
    (word overlap, Jaccard >= 0.5, is reported as leakage),
  - every table of the schema has Serbian terms.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from db import Database  # noqa: E402
from rag import load_documents  # noqa: E402


def words(s: str) -> set[str]:
    return {w[:6] for w in re.findall(r"\w+", s.lower()) if len(w) > 2}


def main() -> int:
    kb = yaml.safe_load((HERE / "knowledge.yaml").read_text(encoding="utf-8"))
    # examples must not resemble questions of the development set nor of the test set
    tests = json.loads((HERE.parent / "questions.json").read_text(encoding="utf-8"))
    if (HERE.parent / "questions_test.json").exists():
        tests += json.loads((HERE.parent / "questions_test.json").read_text(encoding="utf-8"))
    db = Database()
    problems = 0
    for e in kb["examples"]:
        r = db.run("admin", 9, e["sql"])
        if not r.ok:
            print(f"FAIL {e['id']}: {r.error}")
            problems += 1
        elif not r.rows or all(v is None for row in r.rows for v in row) or r.rows == [(0,)]:
            print(f"FAIL {e['id']}: returns no data")
            problems += 1
        w = words(e["question"])
        for q in tests:
            j = len(w & words(q["question"])) / len(w | words(q["question"]))
            if j >= 0.5:
                print(f"LEAK {e['id']} ~ {q['id']} (Jaccard {j:.2f}): {q['question']}")
                problems += 1
    tables = [d["id"] for d in load_documents() if d["kind"] == "table"]
    for t in tables:
        if not kb["table_terms"].get(t):
            print(f"FAIL no Serbian terms for table {t}")
            problems += 1
    docs = load_documents()
    print(f"{len(kb['examples'])} examples, {len(kb['rules'])} rules, {len(tables)} tables, "
          f"{len(docs)} documents; {'OK' if not problems else f'{problems} problems'}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
