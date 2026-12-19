"""Schema description given to the model (all approaches start from it).

    python eval/schema_doc.py     # writes eval/context/schema_bare.sql and schema_full.sql

The text is compact DDL read from the live database catalog:
  - every table and view of schema uni,
  - columns with type, NOT NULL, primary and foreign keys,
  - the allowed values of text columns (CHECK ... IN (...)),
  - only in schema_full.sql: table and column comments.

schema_bare.sql is the structure only and is what the baseline gets.  The
comments describe meaning and business rules (e.g. "at least 30 points to
register an exam"); that knowledge is what the RAG approaches add, so giving
it to the baseline as well would blur the comparison.  schema_full.sql is
kept for an optional extra run (baseline with a documented schema).
Tables used only for the security mechanism (schema sec) are not included.
It is read as admin, so it describes the whole schema, not what one role
may see: in the baseline the model is not told who is asking.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from db import Database

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "context"

Q_OBJECTS = """
SELECT c.relname, 'k_' || c.relkind::text, coalesce(obj_description(c.oid, 'pg_class'), '')
FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'uni' AND c.relkind IN ('r', 'v')
ORDER BY c.relkind, c.oid
"""
Q_COLUMNS = """
SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull,
       coalesce(col_description(c.oid, a.attnum), ''), a.attnum
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = c.oid AND a.attnum > 0 AND NOT a.attisdropped
WHERE n.nspname = 'uni' AND c.relkind IN ('r', 'v')
ORDER BY c.relname, a.attnum
"""
Q_CONSTRAINTS = """
SELECT c.relname, 'k_' || k.contype::text, pg_get_constraintdef(k.oid)
FROM pg_constraint k
JOIN pg_class c ON c.oid = k.conrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'uni' AND k.contype IN ('p', 'f', 'c', 'u')
-- 'k_' prefix: the psql back end would otherwise read 'f' and 't' as booleans
ORDER BY c.relname, k.contype
"""


def build(db: Database, comments: bool) -> str:
    def q(sql):
        r = db.run("admin", 9, sql)
        if not r.ok:
            raise RuntimeError(r.error)
        return r.rows

    objects = q(Q_OBJECTS)
    cols: dict[str, list] = {}
    for t, name, typ, notnull, comment, _ in q(Q_COLUMNS):
        cols.setdefault(t, []).append([name, typ, notnull, comment])
    pk, fk, enum, uniq = {}, {}, {}, {}
    for t, kind, d in q(Q_CONSTRAINTS):
        if kind == "k_p":
            pk[t] = re.findall(r"\w+", d.split("(", 1)[1])
        elif kind == "k_f":
            m = re.match(r"FOREIGN KEY \(([^)]*)\) REFERENCES (?:uni\.)?(\w+)(?:\(([^)]*)\))?", d)
            if m:
                src = [s.strip() for s in m.group(1).split(",")]
                ref = m.group(2) + ("(" + m.group(3) + ")" if m.group(3) else "")
                if len(src) == 1:
                    fk[(t, src[0])] = ref
        elif kind == "k_c":
            m = re.search(r"\(\((\w+) = ANY \(ARRAY\[(.*)\]\)\)\)", d)
            if m:
                enum[(t, m.group(1))] = re.findall(r"'([^']*)'", m.group(2))
        elif kind == "k_u":
            uniq.setdefault(t, []).append(d.replace("UNIQUE ", "UNIQUE"))

    out = ["-- PostgreSQL schema \"uni\": information system of Univerzitet Metropolitan",
           "-- (campuses in Belgrade and Niš). Text values in data are in Serbian.", ""]
    for name, kind, comment in objects:
        word = "VIEW" if kind == "k_v" else "TABLE"
        if comment and comments:
            out.append(f"-- {comment}")
        out.append(f"CREATE {word} {name} (")
        lines = []
        for col, typ, notnull, ccomment in cols.get(name, []):
            typ = typ.replace("character varying", "varchar").replace("timestamp with time zone", "timestamptz")
            parts = [f"  {col} {typ}"]
            if kind == "k_r" and col in pk.get(name, []) and len(pk[name]) == 1:
                parts.append("PRIMARY KEY")
            if (name, col) in fk:
                parts.append(f"REFERENCES {fk[(name, col)]}")
            if notnull and kind == "k_r" and "PRIMARY KEY" not in parts:
                parts.append("NOT NULL")
            notes = []
            if (name, col) in enum:
                notes.append("values: " + ", ".join(enum[(name, col)]))
            if ccomment and comments:
                notes.append(ccomment)
            lines.append([" ".join(parts), "; ".join(notes)])
        if kind == "k_r" and len(pk.get(name, [])) > 1:
            lines.append([f"  PRIMARY KEY ({', '.join(pk[name])})", ""])
        for u in uniq.get(name, []):
            lines.append([f"  {u}", ""])
        for i, (text, note) in enumerate(lines):
            sep = "," if i < len(lines) - 1 else ""
            out.append(text + sep + (f"  -- {note}" if note else ""))
        out.append(");")
        out.append("")
    return "\n".join(out)


def main() -> int:
    db = Database()
    OUT_DIR.mkdir(exist_ok=True)
    for variant, comments in (("bare", False), ("full", True)):
        text = build(db, comments)
        out = OUT_DIR / f"schema_{variant}.sql"
        out.write_text(text, encoding="utf-8")
        print(f"{out.relative_to(HERE.parent)}: {text.count('CREATE TABLE')} tables, "
              f"{text.count('CREATE VIEW')} views, {len(text)} characters (~{len(text) // 4} tokens)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
