"""Complexity level (1-4) of a SQL query, computed from its text.

The level is derived mechanically so that it cannot be tuned per question:

  L1  one table, no grouping              SELECT ... FROM student
  L2  2-3 tables, or one table + GROUP BY  student JOIN study_program
  L3  GROUP BY over 2+ tables, or 4+ tables
  L4  subquery, CTE, window function, set operation (UNION ...),
      or 5+ tables combined with aggregation

"Tables" counts every reference after FROM / JOIN, so a self-join counts
twice and a view (v_passed_course) counts once.
"""
from __future__ import annotations

import re

AGG = re.compile(r"\b(count|sum|avg|min|max)\s*\(")


def features(sql: str) -> dict:
    s = _clean(sql)
    tables = re.findall(r"\b(?:from|join)\s+(?!\()(?!lateral\b)([a-z_][a-z0-9_.]*)", s)
    return {
        "tables": len(tables),
        "table_names": sorted(set(tables)),
        "group_by": bool(re.search(r"\bgroup\s+by\b", s)),
        "aggregate": bool(AGG.search(s)),
        "subquery": bool(re.search(r"\(\s*select\b", s)),
        "cte": bool(re.match(r"\s*with\b", s)),
        "window": bool(re.search(r"\bover\s*\(", s)),
        "set_op": bool(re.search(r"\b(union|intersect|except)\b", s)),
    }


def level(sql: str) -> int:
    f = features(sql)
    if f["subquery"] or f["cte"] or f["window"] or f["set_op"] \
            or (f["tables"] >= 5 and (f["aggregate"] or f["group_by"])):
        return 4
    if (f["group_by"] and f["tables"] >= 2) or f["tables"] >= 4:
        return 3
    if f["tables"] >= 2 or f["group_by"]:
        return 2
    return 1


def _clean(sql: str) -> str:
    s = re.sub(r"--[^\n]*", " ", sql)                 # line comments
    s = re.sub(r"/\*.*?\*/", " ", s, flags=re.S)      # block comments
    s = re.sub(r"'(?:[^']|'')*'", "''", s)            # string literals
    s = s.lower()
    # FROM inside functions is not a table: extract(year FROM x), substring(x FROM 1) ...
    s = re.sub(r"\b(extract|substring|trim|overlay|position)\s*\(([^()]|\([^()]*\))*\)", "f()", s)
    return s


if __name__ == "__main__":
    tests = {
        "SELECT index_number FROM student": 1,
        "SELECT status, count(*) FROM student GROUP BY status": 2,
        "SELECT * FROM student s JOIN study_program p ON true": 2,
        "SELECT p.name, count(*) FROM student s JOIN study_program p ON true GROUP BY 1": 3,
        "SELECT * FROM a JOIN b ON 1=1 JOIN c ON 1=1 JOIN d ON 1=1": 3,
        "SELECT * FROM a WHERE x = (SELECT max(x) FROM a)": 4,
        "WITH t AS (SELECT 1) SELECT * FROM t": 4,
        "SELECT rank() OVER (ORDER BY x) FROM a": 4,
        "SELECT count(*) FROM a JOIN b ON 1=1 JOIN c ON 1=1 JOIN d ON 1=1 JOIN e ON 1=1": 4,
        "SELECT extract(year FROM hire_date), count(*) FROM teacher GROUP BY 1": 2,
        "SELECT 'from x join y' FROM teacher": 1,
    }
    for q, want in tests.items():
        got = level(q)
        assert got == want, (q, got, want)
    print("sql_level: all", len(tests), "self-tests passed")
