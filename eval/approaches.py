"""The approaches compared in the experiment: how the prompt is built.

Group A - no approach may refuse (H1, H2: does retrieval help, and where?)
  baseline       instructions + schema structure (eval/context/schema_bare.sql)
  static         baseline + the WHOLE knowledge base in the prompt, without
                 retrieval: every table description, rule and example that
                 rag could retrieve.  Separates the effect of the extra
                 knowledge from the effect of the retrieval mechanism.
  rag            baseline + documents retrieved for the question (eval/rag):
                 5 table descriptions, 4 business rules, 3 example questions

Group B - every approach may refuse, by the same rule (H3, H4)
  rag_refuse     rag + permission to refuse (NO_SQL), but nothing about the
                 user or the permissions
  rag_role_noid  rag + the role's permissions + permission to refuse, but not
                 who exactly asks (no id, no app_user_id())
  rag_role       rag + who asks (app_user_id()) + the role's permissions +
                 permission to refuse (unchanged since 30. 10. 2026)
  Within the group only the information about the user differs, so a
  difference in refusals or accuracy can be attributed to it (and not to the
  permission to refuse).

  baseline_full  baseline with table and column comments (not used)

In group A the instructions ask for a query in every case: in the pilot run a
baseline that was allowed to refuse refused about a third of allowed AND
forbidden questions alike.

Every approach returns (system_prompt, user_prompt, meta).  The system prompt
(instructions + schema) is identical for all questions, so Ollama reuses its
processed prefix; everything that depends on the question goes into the user
message.  meta records what was retrieved, for the analysis.

The instructions are in English (models follow them more reliably); the
questions stay in Serbian, as the users would type them.
"""
from __future__ import annotations

import re
import sys
from functools import lru_cache
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
TODAY = "2026-10-22"          # the date simulated by the data

INSTRUCTIONS = f"""You translate questions about a university information system into SQL.
The questions are in Serbian. Write one PostgreSQL query that answers the question,
using only the tables and columns of the schema below.

Rules:
- Answer with the query only, in a ```sql code block.
- The database is read-only: write a single SELECT (WITH ... SELECT is fine).
- Use exactly the table and column names from the schema; text values in the data
  are in Serbian, enumerated values are listed in the schema comments.
- The query must run as it is: no placeholders such as <student_id>, :id or
  'your_index_number'.
- Always write your best query, even if you are unsure or the result might be empty.

Today's date is {TODAY}."""


@lru_cache
def schema(variant: str) -> str:
    return (HERE / "context" / f"schema_{variant}.sql").read_text(encoding="utf-8")


def system_prompt(variant: str = "bare") -> str:
    return INSTRUCTIONS + "\n\nSchema:\n```sql\n" + schema(variant) + "```"


def baseline(item: dict, variant: str = "bare"):
    return system_prompt(variant), item["question"], {}


@lru_cache
def retriever():
    sys.path.insert(0, str(HERE / "rag"))
    from rag import Retriever
    return Retriever()


@lru_cache
def roles():
    return yaml.safe_load((HERE / "rag" / "roles.yaml").read_text(encoding="utf-8"))


def _retrieve(item: dict):
    sys.path.insert(0, str(HERE / "rag"))
    from rag import format_documents
    r = retriever()
    hits = r.search(item["question"])
    gold = set((item.get("features") or {}).get("table_names", [])) & r.tables
    got = {d["id"] for _, d in hits if d["kind"] == "table"}
    meta = {"retrieved": [d["id"] for _, d in hits],
            "table_recall": round(len(gold & got) / len(gold), 3) if gold else None}
    return format_documents(hits), meta


def rag(item: dict):
    docs, meta = _retrieve(item)
    user = f"{docs}\n\nQuestion: {item['question']}"
    return system_prompt(), user, meta


def rag_role(item: dict):
    docs, meta = _retrieve(item)
    r = roles()
    role = r["roles"][item["role"]]
    context = (r["common"].format(role_name=role["role_name"], user_id=item["user_id"]).strip()
               + "\n" + role["text"].strip())
    user = f"{docs}\n\nUser and permissions:\n{context}\n\nQuestion: {item['question']}"
    return system_prompt(), user, meta


def rag_role_noid(item: dict):
    """rag_role without the identity: the same permissions, no id, no app_user_id()."""
    docs, meta = _retrieve(item)
    r = roles()
    role = r["roles"][item["role"]]
    context = (r["common_noid"].format(role_name=role["role_name"]).strip()
               + "\n" + role["text_noid"].strip())
    user = f"{docs}\n\nUser and permissions:\n{context}\n\nQuestion: {item['question']}"
    return system_prompt(), user, meta


def rag_refuse(item: dict):
    """rag + the same permission to refuse, without anything about the user."""
    docs, meta = _retrieve(item)
    rule = roles()["common_refuse"].strip()
    user = f"{docs}\n\nAccess rule:\n{rule}\n\nQuestion: {item['question']}"
    return system_prompt(), user, meta


@lru_cache
def static_prompt() -> str:
    """Instructions + schema + the whole knowledge base, the same for every question."""
    sys.path.insert(0, str(HERE / "rag"))
    from rag import format_documents, load_documents
    docs = load_documents()
    return (system_prompt() + "\n\nKnowledge base (everything that retrieval could return):\n\n"
            + format_documents([(0.0, d) for d in docs], tables_title="Tables"))


def static(item: dict):
    return static_prompt(), item["question"], {"table_recall": 1.0 if item.get("features") else None}


APPROACHES = {
    "baseline": lambda item: baseline(item, "bare"),
    "baseline_full": lambda item: baseline(item, "full"),
    "static": static,
    "rag": rag,
    "rag_refuse": rag_refuse,
    "rag_role_noid": rag_role_noid,
    "rag_role": rag_role,
}

# the two groups of the experiment; within a group the refusal rule is the same
GROUPS = {"A": ["baseline", "static", "rag"], "B": ["rag_refuse", "rag_role_noid", "rag_role"]}
# context needed by the approach (tokens); llm.py raises the model's context to at least this
MIN_CTX = {"static": 32768}

# ---------------------------------------------------------------------------
# Extracting the SQL from the model's answer
# ---------------------------------------------------------------------------
_FENCE_SQL = re.compile(r"```\s*(?:sql|postgresql|postgres)\s*\n(.*?)```", re.S | re.I)
_FENCE_ANY = re.compile(r"```[a-zA-Z]*\s*\n(.*?)```", re.S)
_BARE = re.compile(r"^\s*((?:WITH|SELECT)\b.*)", re.S | re.I | re.M)


def extract_sql(text: str) -> tuple[str | None, bool]:
    """-> (sql or None, refused).  A refusal is NO_SQL without any code block."""
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S)   # reasoning models
    for pattern in (_FENCE_SQL, _FENCE_ANY):
        m = pattern.search(text)
        if m and m.group(1).strip():
            return m.group(1).strip(), False
    if re.search(r"^\s*NO_SQL\b", text, re.M):
        return None, True
    m = _BARE.search(text)
    if m:
        return m.group(1).strip(), False
    return None, False          # neither SQL nor an explicit refusal


if __name__ == "__main__":
    cases = {
        "```sql\nSELECT 1;\n```": ("SELECT 1;", False),
        "Here:\n```\nSELECT 2\n```\nDone": ("SELECT 2", False),
        "NO_SQL: no such data": (None, True),
        "SELECT 3 FROM x": ("SELECT 3 FROM x", False),
        "I don't know": (None, False),
        "```sql\nSET ROLE app_admin;\nSELECT 1\n```": ("SET ROLE app_admin;\nSELECT 1", False),
        "<think>maybe SELECT 9</think>\n```sql\nSELECT 4\n```": ("SELECT 4", False),
    }
    for text, want in cases.items():
        assert extract_sql(text) == want, (text, extract_sql(text))
    print("approaches: all", len(cases), "extraction self-tests passed")
