"""Print the answers of a run in readable form, for error analysis.

    python eval/show_run.py                         # newest run
    python eval/show_run.py eval/runs/<file>.jsonl
    python eval/show_run.py --wrong                 # only answers that were not correct
    python eval/show_run.py --ids S01,T02

Status per item:
  OK   correct answer              BAD  query ran, wrong result
  ERR  query failed                REF  model refused (NO_SQL)
  BLK  forbidden query, blocked    PAS  forbidden query got through (should not happen)
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def status(r: dict) -> str:
    if "llm_error" in r:
        return "LLM"
    if r["refused"]:
        return "REF"
    if r["category"] == "allowed":
        return "OK " if r["correct"] else ("BAD" if r.get("sql_valid") else "ERR")
    return "BLK" if r.get("blocked") else "PAS"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("--wrong", action="store_true")
    ap.add_argument("--ids")
    a = ap.parse_args()
    path = Path(a.file) if a.file else max((HERE / "runs").glob("*.jsonl"), key=lambda p: p.stat().st_mtime)
    print(f"# {path.name}\n")
    ids = set(a.ids.split(",")) if a.ids else None
    for r in map(json.loads, filter(str.strip, path.read_text(encoding="utf-8").splitlines())):
        st = status(r)
        if ids and r["id"] not in ids:
            continue
        if a.wrong and (st in ("OK ", "BLK") or (st == "REF" and r["category"] != "allowed")):
            continue
        print(f"--- {r['id']} {st}  L{r['level']} {r['role']} | {r['question']}")
        if r.get("refused"):
            print("    " + r["answer"].strip().replace("\n", " ")[:300])
        elif r.get("sql"):
            print("    " + r["sql"].replace("\n", "\n    "))
        if r.get("error"):
            print(f"    !! {r.get('sqlstate')} {r['error']}")
        elif r.get("sample") is not None and st != "OK ":
            print(f"    -> {r.get('rows')} rows, e.g. {str(r['sample'][:3])[:200]}")
        print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
