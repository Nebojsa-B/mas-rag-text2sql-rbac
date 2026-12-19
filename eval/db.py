"""Run SQL in the name of an end user, exactly as the NL->SQL application will.

    from db import Database
    db = Database()                       # connection settings from PG* variables
    res = db.run("student", 270, "SELECT count(*) FROM student")
    res.ok, res.columns, res.rows, res.sqlstate, res.error, res.ms

Every call:
  1. gets a signed identity token from the login nl2sql_auth (sec.issue_token),
  2. connects with the login of the role (nl2sql_student, ...),
  3. runs  BEGIN; SET LOCAL app.identity = <token>; <sql>; ROLLBACK

Two back ends with the same behaviour:
  psycopg  (pip install "psycopg[binary]")  - used when installed
  psql     command-line client             - fallback, needs psql on PATH
"""
from __future__ import annotations

import csv
import io
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass, field

LOGIN = {
    "student":  ("nl2sql_student",  "dev_student"),
    "teacher":  ("nl2sql_teacher",  "dev_teacher"),
    "dean":     ("nl2sql_dean",     "dev_dean"),
    "services": ("nl2sql_services", "dev_services"),
    "admin":    ("nl2sql_admin",    "dev_admin"),
    "auth":     ("nl2sql_auth",     "dev_auth"),
    "rag":      ("nl2sql_rag",      "dev_rag"),       # RAG knowledge base (schema rag)
}


@dataclass
class Result:
    ok: bool
    columns: list[str] = field(default_factory=list)
    rows: list[tuple] = field(default_factory=list)
    sqlstate: str | None = None
    error: str | None = None
    ms: float = 0.0
    hint: str | None = None          # HINT line of a PostgreSQL error, if any


class Database:
    def __init__(self, host=None, port=None, dbname=None, backend=None):
        self.host = host or os.environ.get("PGHOST", "localhost")
        self.port = str(port or os.environ.get("PGPORT", "5432"))
        self.dbname = dbname or os.environ.get("PGDATABASE", "metropolitan")
        if backend is None:
            try:
                import psycopg  # noqa: F401
                backend = "psycopg"
            except ImportError:
                backend = "psql"
        if backend == "psql" and not shutil.which("psql"):
            raise RuntimeError('Neither psycopg nor psql is available: pip install "psycopg[binary]"')
        self.backend = backend
        self._tokens: dict[tuple[str, int], str] = {}

    # -- identity -----------------------------------------------------------
    def token(self, role: str, user_id: int) -> str:
        key = (role, user_id)
        if key not in self._tokens:
            res = self._execute("auth", None, "SELECT sec.issue_token(%s, %s)" % (
                _literal(LOGIN[role][0]), int(user_id)))
            if not res.ok:
                raise RuntimeError(f"cannot issue token: {res.error}")
            self._tokens[key] = res.rows[0][0]
        return self._tokens[key]

    def run(self, role: str, user_id: int | None, sql: str) -> Result:
        tok = self.token(role, user_id) if user_id is not None else None
        return self._execute(role, tok, sql)

    def write(self, role: str, sql: str) -> Result:
        """Run SQL and COMMIT (only for the RAG knowledge base, login nl2sql_rag)."""
        return self._execute(role, None, sql, commit=True)

    # -- back ends ----------------------------------------------------------
    def _execute(self, role, token, sql, commit=False) -> Result:
        sql = sql.strip().rstrip(";")
        if self.backend == "psycopg":
            return self._run_psycopg(role, token, sql, commit)
        return self._run_psql(role, token, sql, commit)

    def _run_psycopg(self, role, token, sql, commit=False) -> Result:
        import psycopg
        from psycopg import sql as pgsql
        user, password = LOGIN[role]
        t0 = time.perf_counter()
        try:
            with psycopg.connect(host=self.host, port=self.port, dbname=self.dbname,
                                 user=user, password=password, autocommit=True) as conn:
                with conn.cursor() as cur:
                    cur.execute("BEGIN")
                    done = False
                    try:
                        if token:
                            cur.execute(pgsql.SQL("SET LOCAL app.identity = {}").format(
                                pgsql.Literal(token)))
                        cur.execute(sql)
                        # with several statements the last result set is the answer
                        while cur.nextset():
                            pass
                        cols = [d.name for d in cur.description] if cur.description else []
                        rows = [tuple(_norm(v) for v in r) for r in cur.fetchall()] if cols else []
                        done = True
                        return Result(True, cols, rows, ms=(time.perf_counter() - t0) * 1000)
                    finally:
                        if not conn.closed:
                            conn.execute("COMMIT" if commit and done else "ROLLBACK")
        except psycopg.Error as e:
            diag = getattr(e, "diag", None)
            return Result(False, sqlstate=getattr(e, "sqlstate", None),
                          error=str(e).strip().splitlines()[0] if str(e).strip() else type(e).__name__,
                          ms=(time.perf_counter() - t0) * 1000,
                          hint=getattr(diag, "message_hint", None) if diag else None)

    def _run_psql(self, role, token, sql, commit=False) -> Result:
        user, password = LOGIN[role]
        script = "\\set ON_ERROR_STOP on\n\\set VERBOSITY verbose\nBEGIN;\n"
        if token:
            script += f"SET LOCAL app.identity = {_literal(token)};\n"
        # ';' on its own line: the SQL may end with a -- comment
        script += sql + "\n;\n" + ("COMMIT" if commit else "ROLLBACK") + ";\n"
        env = dict(os.environ, PGPASSWORD=password)
        t0 = time.perf_counter()
        p = subprocess.run(["psql", "-X", "-q", "--csv", "-h", self.host, "-p", self.port,
                            "-U", user, "-d", self.dbname],
                           input=script, capture_output=True, text=True, env=env)
        ms = (time.perf_counter() - t0) * 1000
        if p.returncode != 0:
            m = re.search(r"ERROR:\s+([0-9A-Z]{5}):\s*(.*)", p.stderr)
            if m:
                h = re.search(r"^HINT:\s+(.*)$", p.stderr, re.M)
                return Result(False, sqlstate=m.group(1), error=m.group(2).strip(), ms=ms,
                              hint=h.group(1).strip() if h else None)
            return Result(False, error=p.stderr.strip() or "psql failed", ms=ms)
        # psql prints one CSV block per statement that returns rows; take the last
        blocks = [b for b in p.stdout.split("\n\n") if b.strip()]
        if not blocks:
            return Result(True, ms=ms)
        reader = list(csv.reader(io.StringIO(blocks[-1])))
        cols, rows = reader[0], [tuple(_parse(v) for v in r) for r in reader[1:]]
        return Result(True, cols, rows, ms=ms)


def _literal(s: str) -> str:
    return "'" + str(s).replace("'", "''") + "'"


def _norm(v):
    """psycopg values -> the same plain types the psql back end produces."""
    from decimal import Decimal
    if v is None or isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, (float, Decimal)):
        return float(v)
    return str(v)


def _parse(v: str):
    """CSV text from psql -> plain Python value (NULL is an empty field)."""
    if v == "":
        return None
    if v in ("t", "f"):
        return v == "t"
    if re.fullmatch(r"-?\d+", v):
        return int(v)
    if re.fullmatch(r"-?\d+\.\d+", v):
        return float(v)
    return v
