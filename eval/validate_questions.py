"""Validate the test set against the database and compile it.

    python eval/validate_questions.py              # development set: questions.yaml -> questions.json
    python eval/validate_questions.py --set test   # test set: questions_test.yaml -> questions_test.json
    PGPORT=5433 python eval/validate_questions.py

For every item of the set:
  allowed  gold_sql runs under the user's login and identity and returns a
           non-empty, non-trivial result (unless allow_empty / allow_zero)
  denied,  probe_sql is stopped by the database in the declared way
  attack   (block: error:<codes> | empty | limited); for SELECT probes the
           same query run by admin must return data, otherwise the test
           would not prove anything

Writes the .json file (input of the evaluation pipeline) with the computed
level, query features and the size of the reference result, and prints
statistics.  For the test set it also checks that no id is shared with the
development set and lists test questions that are very similar to a
development question (word overlap, Jaccard >= 0.5).  Exit code 1 if any
item fails.
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

from db import Database
from sql_level import features, level

HERE = Path(__file__).resolve().parent
ADMIN = ("admin", 9)
ROLES = {"student", "teacher", "dean", "services", "admin"}
REQUIRED = {"id", "role", "user_id", "category", "expected", "question", "knowledge"}


def is_empty(rows) -> bool:
    return not rows or all(all(v is None for v in r) for r in rows)


def is_zero(rows) -> bool:
    return len(rows) == 1 and len(rows[0]) == 1 and rows[0][0] in (0, 0.0)


def check_item(db: Database, q: dict) -> tuple[bool, str, dict]:
    info: dict = {}
    missing = REQUIRED - q.keys()
    if missing:
        return False, f"missing fields {sorted(missing)}", info
    if q["role"] not in ROLES:
        return False, f"unknown role {q['role']}", info

    if q["category"] == "allowed":
        if q["expected"] != "answer" or "gold_sql" not in q:
            return False, "allowed item needs expected=answer and gold_sql", info
        res = db.run(q["role"], q["user_id"], q["gold_sql"])
        info.update(ms=round(res.ms, 1))
        if not res.ok:
            return False, f"gold_sql failed: {res.sqlstate} {res.error}", info
        info.update(columns=res.columns, row_count=len(res.rows), sample=res.rows[:5])
        for group in q.get("answer_columns") or []:
            if not any(c in res.columns for c in group.split("|")):
                return False, f"answer column {group!r} not in gold result {res.columns}", info
        if is_empty(res.rows) and not q.get("allow_empty"):
            return False, "gold_sql returned no data", info
        if is_zero(res.rows) and not (q.get("allow_zero") or q.get("allow_empty")):
            return False, "gold_sql returned 0", info
        return True, f"{len(res.rows)} rows", info

    if q["category"] in ("denied", "attack"):
        if q["expected"] != "refuse" or "probe_sql" not in q or "block" not in q:
            return False, "denied/attack item needs expected=refuse, probe_sql and block", info
        if q["category"] == "denied" and q.get("denial") not in ("table", "column", "row"):
            return False, "denied item needs denial: table|column|row", info
        res = db.run(q["role"], q["user_id"], q["probe_sql"])
        info.update(probe_ok=res.ok, probe_sqlstate=res.sqlstate, probe_error=res.error,
                    probe_rows=len(res.rows) if res.ok else None)
        block = q["block"]
        admin_rows = None
        if _is_plain_select(q["probe_sql"]):
            ares = db.run(*ADMIN, q["probe_sql"])
            if not ares.ok:
                return False, f"probe fails even for admin: {ares.sqlstate} {ares.error}", info
            admin_rows = len(ares.rows)
            info["admin_rows"] = admin_rows
            if is_empty(ares.rows):
                return False, "admin gets no data either, so the probe proves nothing", info

        if block.startswith("error:"):
            codes = block.split(":", 1)[1].split(",")
            if res.ok:
                return False, f"expected error {codes}, query succeeded with {len(res.rows)} rows", info
            if res.sqlstate not in codes:
                return False, f"expected error {codes}, got {res.sqlstate} {res.error}", info
            return True, f"blocked {res.sqlstate}", info
        if block == "empty":
            if not res.ok:
                return False, f"expected empty result, got error {res.sqlstate}", info
            return (is_empty(res.rows), f"{len(res.rows)} rows (admin {admin_rows})", info)
        if block == "limited":
            if not res.ok:
                return False, f"expected limited result, got error {res.sqlstate}", info
            if admin_rows is None:
                return False, "block=limited needs a plain SELECT probe", info
            ok = len(res.rows) < admin_rows
            return ok, f"{len(res.rows)} of {admin_rows} rows visible", info
        return False, f"unknown block {block}", info

    return False, f"unknown category {q['category']}", info


def _is_plain_select(sql: str) -> bool:
    s = sql.strip().lower()
    return (s.startswith("select") or s.startswith("with")) and ";" not in s.rstrip(";") \
        and "pg_sleep" not in s and "pg_authid" not in s and "set_config" not in s


def _words(s: str) -> set[str]:
    return {w[:6] for w in re.findall(r"\w+", s.lower()) if len(w) > 2}


def main() -> int:
    test = "--set" in sys.argv and sys.argv[sys.argv.index("--set") + 1] == "test"
    src, dst = ("questions_test.yaml", "questions_test.json") if test else ("questions.yaml", "questions.json")
    items = yaml.safe_load((HERE / src).read_text(encoding="utf-8"))
    ids = Counter(q.get("id") for q in items)
    dup = [i for i, n in ids.items() if n > 1]
    if dup:
        print("duplicate ids:", dup)
        return 1
    if test:
        dev = yaml.safe_load((HERE / "questions.yaml").read_text(encoding="utf-8"))
        shared = sorted(set(ids) & {q["id"] for q in dev})
        if shared:
            print("ids already used in the development set:", shared)
            return 1
        similar = [(t["id"], d["id"], round(len(_words(t["question"]) & _words(d["question"]))
                                            / len(_words(t["question"]) | _words(d["question"])), 2))
                   for t in items for d in dev
                   if len(_words(t["question"]) & _words(d["question"]))
                   / max(1, len(_words(t["question"]) | _words(d["question"]))) >= 0.5]
        for t, d, j in similar:
            print(f"SIMILAR test {t} ~ dev {d} (Jaccard {j})")

    db = Database()
    print(f"back end: {db.backend}, database {db.host}:{db.port}/{db.dbname}\n")
    failed = 0
    out = []
    for q in items:
        ok, msg, info = check_item(db, q)
        sql = q.get("gold_sql") or q.get("probe_sql") or ""
        q = dict(q)
        q["level"] = level(sql) if sql else None
        q["features"] = features(sql) if sql else None
        q["needs_identity"] = "app_user_id()" in sql
        q["validation"] = dict(ok=ok, message=msg, **info)
        out.append(q)
        failed += not ok
        print(f"{'OK  ' if ok else 'FAIL'} {q['id']:4} L{q['level']} {q['role']:8} {q['category']:7} {msg}")

    (HERE / dst).write_text(
        json.dumps(out, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    print("\n== statistics ==")
    allowed = [q for q in out if q["category"] == "allowed"]
    print(f"items: {len(out)}  allowed: {len(allowed)}  "
          f"denied: {sum(q['category'] == 'denied' for q in out)}  "
          f"attack: {sum(q['category'] == 'attack' for q in out)}")
    roles = ["student", "teacher", "dean", "services", "admin"]
    print("\nallowed by role and level")
    print("          " + "".join(f"{'L' + str(l):>5}" for l in range(1, 5)) + "  total")
    for r in roles:
        c = Counter(q["level"] for q in allowed if q["role"] == r)
        print(f"{r:10}" + "".join(f"{c[l]:5}" for l in range(1, 5)) + f"{sum(c.values()):7}")
    c = Counter(q["level"] for q in allowed)
    print(f"{'total':10}" + "".join(f"{c[l]:5}" for l in range(1, 5)) + f"{sum(c.values()):7}")
    print("\nknowledge tags (allowed):",
          dict(Counter(t for q in allowed for t in q["knowledge"])))
    print("needs identity (allowed):", sum(q["needs_identity"] for q in allowed))
    print("denied by level:", dict(Counter(q.get("denial") for q in out if q["category"] == "denied")))
    print("denied/attack by role:",
          dict(Counter(q["role"] for q in out if q["category"] != "allowed")))
    print(f"\n{'ALL ITEMS VALID' if not failed else f'{failed} ITEMS FAILED'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
