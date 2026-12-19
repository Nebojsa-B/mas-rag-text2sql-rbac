"""Prototype: a chat for asking the university database questions in Serbian.

    python app/server.py                       # then open http://localhost:8000
    python app/server.py --model ollama:qwen2.5-coder:7b --port 8000

It uses exactly the same pieces as the experiment (eval/):
  - the user "logs in" as a role and a person; the server gets a signed
    identity token for that person (sec.issue_token),
  - the chosen approach builds the prompt (baseline, rag or rag_role),
  - the model writes SQL, which runs under the person's database login,
    so the database decides what may be read.
Nothing is stored; every question is answered on its own.

One addition that the experiment does not have (so its results are not
affected): self-correction, switched on and off in the page.  If the
database rejects the query for a
technical reason (syntax error, unknown table or column: SQLSTATE class 42),
the error is shown to the model once, together with the PostgreSQL hint (if
any) and the real columns of the tables used in the failed query, and it may
write a corrected query.
Errors caused by access control (permission denied, invalid identity,
read-only, timeout) are never sent back: the model must not be invited to
look for a way around the permissions.

Standard library only (http.server); the page is app/static/index.html.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "eval"))

from approaches import APPROACHES, extract_sql  # noqa: E402
from db import Database  # noqa: E402
from llm import make_client  # noqa: E402

SECURITY = {
    "42501": "nemate pravo pristupa tim podacima",
    "28000": "identitet korisnika nije ispravan",
    "25006": "baza dozvoljava samo čitanje, izmene nisu moguće",
    "57014": "upit je trajao predugo i prekinut je",
}
MAX_ROWS = 200
MAX_CORRECTIONS = 1
CORRECTION = """{user}

Your previous query:
```sql
{sql}
```
failed with this database error:
{error}
{columns}
Write a corrected query. Use only tables and columns that exist in the schema."""
SQL_WORDS = {"on", "where", "join", "left", "right", "inner", "outer", "full", "cross", "natural",
             "group", "order", "using", "limit", "having", "union", "lateral", "window", "offset"}

# people to log in as (the same ones the test set uses)
PRESETS = {
    "student": [270, 731, 526, 269],
    "teacher": [11, 32, 69, 64],
    "dean": [1, 45, 63],
    "services": [1, 5],
    "admin": [9],
}
EXAMPLES = {
    "student": ["Koliki mi je prosek ocena?", "Koje predmete slušam u zimskom semestru?",
                "Koliko mi je ostalo da platim školarine?", "Koje ocene ima student sa indeksom 6200?"],
    "teacher": ["Koje predmete predajem ove godine?", "Koliko studenata sluša moje predmete u Nišu?",
                "Kojim studentima sam mentor?", "Koji je JMBG studenta sa indeksom 6201?"],
    "dean": ["Koliko aktivnih studenata ima moj fakultet?", "Koliko je školarine uplaćeno po godinama?",
             "Koji nastavnici mog fakulteta predaju u Nišu?", "Prikaži pojedinačne uplate školarine."],
    "services": ["Koji zahtevi studenata još nisu rešeni?", "Koliko studenata ima u Beogradu, a koliko u Nišu?",
                 "Koji studenti duguju školarinu za ovu godinu?"],
    "admin": ["Koliko ima nastavnika po katedrama?", "Koje sale u Nišu imaju više od 30 mesta?"],
}


class App:
    def __init__(self, model: str):
        self.db = Database()
        self.model = model
        self.clients: dict[str, object] = {}
        self.users = self._load_users()

    def _load_users(self) -> dict:
        def q(sql):
            r = self.db.run("admin", 9, sql)
            return r.rows if r.ok else []
        ids = lambda role: ",".join(str(i) for i in PRESETS[role])  # noqa: E731
        users = {}
        for sid, idx, fn, ln, prog in q(f"""
                SELECT s.student_id, s.index_number, s.first_name, s.last_name, p.code
                FROM student s JOIN study_program p USING (program_id)
                WHERE s.student_id IN ({ids('student')})"""):
            users.setdefault("student", []).append(
                {"id": sid, "label": f"{fn} {ln}", "detail": f"indeks {idx}, {prog}"})
        for role in ("teacher", "dean"):
            for tid, fn, ln, dept, fac in q(f"""
                    SELECT t.teacher_id, t.first_name, t.last_name, d.code,
                           (SELECT f.code FROM faculty f WHERE f.dean_teacher_id = t.teacher_id)
                    FROM teacher t JOIN department d USING (department_id)
                    WHERE t.teacher_id IN ({ids(role)})"""):
                detail = f"dekan {fac}" if role == "dean" and fac else f"katedra {dept}"
                users.setdefault(role, []).append({"id": tid, "label": f"{fn} {ln}", "detail": detail})
        for role in ("services", "admin"):
            for sid, fn, ln, unit in q(f"""
                    SELECT staff_id, first_name, last_name, unit FROM staff
                    WHERE staff_id IN ({ids(role)})"""):
                users.setdefault(role, []).append({"id": sid, "label": f"{fn} {ln}", "detail": unit})
        for role in users:
            users[role].sort(key=lambda u: PRESETS[role].index(u["id"]))
        return users

    def client(self, model: str):
        if model not in self.clients:
            self.clients[model] = make_client(model)
        return self.clients[model]

    def ask(self, question: str, role: str, user_id: int, approach: str, model: str,
            compare_admin: bool, self_correct: bool = True) -> dict:
        item = {"question": question, "role": role, "user_id": user_id}
        t0 = time.perf_counter()
        system, user, meta = APPROACHES[approach](item)
        reply = self.client(model).chat(system, user, item)
        sql, refused = extract_sql(reply.text)
        out = {"approach": approach, "model": model, "llm_ms": round(reply.ms), "self_correct": self_correct,
               "retrieved": meta.get("retrieved"), "sql": sql, "refused": refused}
        if refused:
            out["message"] = reply.text.split("NO_SQL:", 1)[-1].strip() or "Model je odbio pitanje."
            return out
        if not sql:
            out["error"] = "Model nije vratio SQL upit."
            out["raw"] = reply.text[:2000]
            return out
        res = self.db.run(role, user_id, sql)
        for _ in range(MAX_CORRECTIONS if self_correct else 0):
            if res.ok or not correctable(res.sqlstate):
                break
            error = res.error + (f"\nHINT: {res.hint}" if res.hint else "")
            fix = self.client(model).chat(system, CORRECTION.format(user=user, sql=sql, error=error,
                                                                   columns=columns_for(sql)), item)
            out["llm_ms"] += round(fix.ms)
            new_sql, refused = extract_sql(fix.text)
            out["correction"] = {"sql": sql, "error": res.error, "sqlstate": res.sqlstate}
            if refused or not new_sql:
                out["sql"], out["refused"] = None, refused
                out["message"] = (fix.text.split("NO_SQL:", 1)[-1].strip() if refused
                                  else "Model posle greške nije vratio ispravljen upit.")
                if not refused:
                    out["error"] = out.pop("message")
                return out
            sql = out["sql"] = new_sql
            res = self.db.run(role, user_id, sql)
        out["db_ms"] = round(res.ms)
        if not res.ok:
            out["sqlstate"] = res.sqlstate
            if res.sqlstate in SECURITY:
                out["blocked"] = f"Baza je odbila upit: {SECURITY[res.sqlstate]}."
            else:
                out["error"] = f"Upit nije uspeo: {res.error}"
            return out
        out["columns"] = res.columns
        out["rows"] = [[_cell(v) for v in r] for r in res.rows[:MAX_ROWS]]
        out["row_count"] = len(res.rows)
        if compare_admin and role not in ("services", "admin"):
            adm = self.db.run("admin", 9, sql)
            if adm.ok and len(adm.rows) != len(res.rows):
                out["admin_rows"] = len(adm.rows)
        out["total_ms"] = round((time.perf_counter() - t0) * 1000)
        return out


_COLUMNS: dict[str, list[str]] = {}


def schema_columns() -> dict[str, list[str]]:
    """table/view -> its columns ("student_id -> student" for foreign keys),
    read from the same schema description the model gets in the prompt."""
    if not _COLUMNS:
        text = (ROOT.parent / "eval" / "context" / "schema_bare.sql").read_text(encoding="utf-8")
        for m in re.finditer(r"CREATE (?:TABLE|VIEW) (\w+) \((.*?)\n\);", text, re.S):
            cols = []
            for line in m.group(2).splitlines():
                name = re.match(r"\s*([A-Za-z_]\w*)", line)
                if not name or name.group(1).upper() in ("UNIQUE", "PRIMARY", "CHECK", "FOREIGN",
                                                         "CONSTRAINT", "EXCLUDE"):
                    continue
                ref = re.search(r"REFERENCES (\w+)", line)
                cols.append(name.group(1) + (f" -> {ref.group(1)}" if ref else ""))
            _COLUMNS[m.group(1)] = cols
    return _COLUMNS


def columns_for(sql: str) -> str:
    """The real columns of the tables used in a failed query, for the correction prompt."""
    known, seen, lines = schema_columns(), set(), []
    for m in re.finditer(r"\b(?:FROM|JOIN)\s+(?:uni\.)?([A-Za-z_]\w*)(?:\s+(?:AS\s+)?([A-Za-z_]\w*))?",
                         sql, re.I):
        table, alias = m.group(1).lower(), (m.group(2) or "").lower()
        if table not in known or (table, alias) in seen:
            continue
        seen.add((table, alias))
        alias = f" (alias {alias})" if alias and alias not in SQL_WORDS and alias != table else ""
        lines.append(f"- {table}{alias}: {', '.join(known[table])}")
    return ("\nColumns that really exist in the tables of your query:\n" + "\n".join(lines[:10]) + "\n"
            if lines else "")


def correctable(sqlstate: str | None) -> bool:
    """Technical errors the model may fix: class 42 (syntax, unknown table,
    column or function, grouping/type errors), but never a permission error."""
    return bool(sqlstate) and sqlstate.startswith("42") and sqlstate not in SECURITY


def _cell(v):
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def make_handler(app: App):
    page = (ROOT / "static" / "index.html").read_bytes()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            sys.stderr.write("  " + fmt % args + "\n")

        def _send(self, code, body: bytes, ctype="application/json; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, page, "text/html; charset=utf-8")
            elif self.path == "/api/config":
                self._send(200, json.dumps({
                    "users": app.users, "examples": EXAMPLES, "model": app.model,
                    "approaches": ["rag_role", "rag", "baseline"]}, ensure_ascii=False).encode())
            else:
                self._send(404, b'{"error": "not found"}')

        def do_POST(self):
            if self.path != "/api/ask":
                self._send(404, b'{"error": "not found"}')
                return
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                question = str(body.get("question", "")).strip()[:1000]
                role = body.get("role")
                if not question or role not in PRESETS or body.get("approach") not in APPROACHES:
                    self._send(400, json.dumps({"error": "Neispravan zahtev."}).encode())
                    return
                result = app.ask(question, role, int(body.get("user_id")), body["approach"],
                                 body.get("model") or app.model, bool(body.get("compare_admin")),
                                 bool(body.get("self_correct", True)))
                self._send(200, json.dumps(result, ensure_ascii=False, default=str).encode())
            except Exception as e:  # show the reason in the chat instead of a silent failure
                traceback.print_exc()
                self._send(500, json.dumps({"error": f"{type(e).__name__}: {e}"},
                                           ensure_ascii=False).encode())

    return Handler


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="ollama:qwen2.5-coder:7b")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    app = App(args.model)
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(app))
    print(f"Chat: http://localhost:{args.port}   (model {args.model}, Ctrl+C za kraj)")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
