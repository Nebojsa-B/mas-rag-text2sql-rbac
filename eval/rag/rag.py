"""Retrieval for the RAG approaches.

    python eval/rag/rag.py build            # embed the knowledge base -> PostgreSQL (pgvector)
    python eval/rag/rag.py search "Koliki mi je prosek ocena?"
    python eval/rag/rag.py recall           # how well retrieval finds the tables of the test set
    python eval/rag/rag.py verify [run.jsonl ...]   # same documents as recorded in earlier runs?

Documents (see knowledge.yaml):
  table    one per table/view: comment, columns with comments and allowed values,
           foreign keys (from eval/context/schema_full.sql) + Serbian terms
  rule     business rules and terminology
  example  question -> SQL pairs

Embeddings: bge-m3 through the local Ollama server (/api/embed).  The
documents and their vectors are stored in PostgreSQL, table rag.document,
with the pgvector extension (db/init/06_rag.sql).  The login nl2sql_rag is
used for this; it has no access to the university data, and the user logins
have no access to the knowledge base.

Search is exact: cosine distance (<=>) to every document, the closest ones of
each kind (default 5 tables, 4 rules, 3 examples), so that the prompt always
gets schema, rules and examples instead of, say, eight similar examples.

RAG_EMBED selects the embedding model: ollama:bge-m3 (default) or hash
(a crude bag-of-words stand-in used only to test the code without Ollama).
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
EVAL = HERE.parent
sys.path.insert(0, str(EVAL))
QUOTA = {"table": 5, "rule": 4, "example": 3}


# ---------------------------------------------------------------------------
# Documents
# ---------------------------------------------------------------------------
def load_documents() -> list[dict]:
    kb = yaml.safe_load((HERE / "knowledge.yaml").read_text(encoding="utf-8"))
    docs = []
    schema = (EVAL / "context" / "schema_full.sql").read_text(encoding="utf-8")
    for m in re.finditer(r"((?:-- [^\n]*\n)*)CREATE (TABLE|VIEW) (\w+) \((.*?)\n\);", schema, re.S):
        comment = " ".join(l[3:] for l in m.group(1).splitlines() if not l.startswith("-- PostgreSQL")
                           and not l.startswith("-- (campuses"))
        name = m.group(3)
        terms = kb["table_terms"].get(name, "")
        text = (f"{m.group(2).lower()} {name}: {comment}\n"
                f"Serbian terms: {terms}\n"
                f"CREATE {m.group(2)} {name} ({m.group(4)}\n);")
        docs.append({"id": name, "kind": "table", "text": text,
                     "embed": f"{name} {comment} {terms} {m.group(4)}"})
    for r in kb["rules"]:
        text = f"Rule {r['id']} - {r['title']}:\n{r['text'].strip()}"
        docs.append({"id": r["id"], "kind": "rule", "text": text, "embed": text})
    for e in kb["examples"]:
        text = f"Question: {e['question']}\nSQL:\n{e['sql'].strip()}"
        docs.append({"id": e["id"], "kind": "example", "text": text,
                     "embed": f"{e['question']}\n{e['sql']}"})
    return docs


def knowledge_hash() -> str:
    h = hashlib.sha256()
    for p in (HERE / "knowledge.yaml", EVAL / "context" / "schema_full.sql"):
        h.update(p.read_bytes())
    return h.hexdigest()[:16]


# ---------------------------------------------------------------------------
# Embedding models
# ---------------------------------------------------------------------------
class OllamaEmbedder:
    def __init__(self, model: str):
        self.model = model
        self.name = f"ollama:{model}"
        self.url = os.environ.get("OLLAMA_HOST", "http://localhost:11434").rstrip("/") + "/api/embed"

    def embed(self, texts: list[str]) -> list[list[float]]:
        sys.path.insert(0, str(EVAL))
        from llm import _post
        out = []
        for i in range(0, len(texts), 16):
            data = _post(self.url, {"model": self.model, "input": texts[i:i + 16]}, {})
            out.extend(data["embeddings"])
        return out


class HashEmbedder:
    """Bag of word stems hashed into 512 buckets.  For testing the code only."""
    name = "hash"

    def embed(self, texts):
        vecs = []
        for t in texts:
            v = [0.0] * 512
            for w in re.findall(r"\w+", t.lower()):
                v[int(hashlib.md5(w[:5].encode()).hexdigest(), 16) % 512] += 1.0
            vecs.append(v)
        return vecs


def make_embedder(spec: str | None = None):
    spec = spec or os.environ.get("RAG_EMBED", "ollama:bge-m3")
    if spec == "hash":
        return HashEmbedder()
    provider, _, model = spec.partition(":")
    if provider == "ollama" and model:
        return OllamaEmbedder(model)
    raise ValueError(f"unknown embedding model {spec!r}")


def _normalize(v):
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [x / n for x in v]


# ---------------------------------------------------------------------------
# Index and search
# ---------------------------------------------------------------------------
def _vector(v) -> str:
    """pgvector literal; float4 precision is what pgvector stores anyway."""
    return "'[" + ",".join(f"{x:.7g}" for x in v) + "]'"


def _db():
    from db import Database
    return Database()


def build(embedder=None) -> int:
    from db import _literal
    embedder = embedder or make_embedder()
    docs = load_documents()
    t0 = time.perf_counter()
    vecs = embedder.embed([d["embed"] for d in docs])
    values = ",\n".join(
        f"({_literal(d['id'])}, {_literal(d['kind'])}, {i}, {_literal(d['text'])}, "
        f"{_literal(d['embed'])}, {_vector(_normalize(v))})"
        for i, (d, v) in enumerate(zip(docs, vecs)))
    sql = (f"DELETE FROM rag.document;\nDELETE FROM rag.index_info;\n"
           f"INSERT INTO rag.index_info (embedder, knowledge) VALUES "
           f"({_literal(embedder.name)}, {_literal(knowledge_hash())});\n"
           f"INSERT INTO rag.document (id, kind, position, content, embed_text, embedding) VALUES\n"
           f"{values}")
    db = _db()
    res = db.write("rag", sql)
    if not res.ok:
        raise RuntimeError(f"cannot store the knowledge base: {res.error}")
    res = db.run("rag", None, "SELECT count(*) FROM rag.document")
    kinds = {k: sum(d["kind"] == k for d in docs) for k in QUOTA}
    print(f"rag.document (PostgreSQL, pgvector): {res.rows[0][0]} documents {kinds}, "
          f"embedder {embedder.name}, {time.perf_counter() - t0:.1f}s")
    return res.rows[0][0]


class Retriever:
    def __init__(self, embedder=None, quota: dict | None = None, db=None):
        self.embedder = embedder or make_embedder()
        self.db = db or _db()
        self.quota = quota or QUOTA
        info = self.db.run("rag", None, "SELECT embedder, knowledge FROM rag.index_info")
        if not info.ok:
            raise RuntimeError(f"cannot read the RAG knowledge base: {info.error}")
        if not info.rows:
            raise RuntimeError("the RAG knowledge base is empty: run  python eval/rag/rag.py build")
        embedder_name, knowledge = info.rows[0]
        if embedder_name != self.embedder.name:
            raise RuntimeError(f"knowledge base was built with {embedder_name}, not {self.embedder.name}: "
                               "run  python eval/rag/rag.py build")
        if knowledge != knowledge_hash():
            raise RuntimeError("knowledge.yaml or the schema changed since the knowledge base was built: "
                               "run  python eval/rag/rag.py build")
        res = self.db.run("rag", None, "SELECT id FROM rag.document WHERE kind = 'table'")
        self.tables = {r[0] for r in res.rows}

    def search(self, question: str) -> list[tuple[float, dict]]:
        q = _vector(_normalize(self.embedder.embed([question])[0]))
        quota = ", ".join(f"('{k}', {i}, {n})" for i, (k, n) in enumerate(self.quota.items()))
        sql = f"""
            WITH q AS (SELECT {q}::vector AS v),
            ranked AS (
                SELECT d.id, d.kind, d.content, d.embed_text, d.embedding <=> q.v AS distance,
                       row_number() OVER (PARTITION BY d.kind
                                          ORDER BY d.embedding <=> q.v, d.position) AS rank
                FROM rag.document d, q)
            SELECT r.id, r.kind, r.content, r.embed_text, 1 - r.distance AS score
            FROM ranked r JOIN (VALUES {quota}) AS quota(kind, ord, k) ON quota.kind = r.kind
            WHERE r.rank <= quota.k
            ORDER BY quota.ord, r.rank"""
        res = self.db.run("rag", None, sql)
        if not res.ok:
            raise RuntimeError(f"RAG search failed: {res.error}")
        return [(float(score), {"id": i, "kind": kind, "text": text, "embed": embed})
                for i, kind, text, embed, score in res.rows]


def format_documents(hits, tables_title: str = "Relevant tables") -> str:
    parts = {"table": [], "rule": [], "example": []}
    for _, d in hits:
        parts[d["kind"]].append(d["text"])
    out = []
    if parts["table"]:
        out.append(f"{tables_title}:\n\n" + "\n\n".join(parts["table"]))
    if parts["rule"]:
        out.append("Rules of the faculty:\n\n" + "\n\n".join(parts["rule"]))
    if parts["example"]:
        out.append("Examples of questions and SQL:\n\n" + "\n\n".join(parts["example"]))
    return "\n\n".join(out)


def recall() -> None:
    """Share of the tables used by each reference query that retrieval returns."""
    items = json.loads((EVAL / "questions.json").read_text(encoding="utf-8"))
    r = Retriever()
    by_level: dict[int, list[float]] = {}
    misses: dict[str, int] = {}
    for q in items:
        if q["category"] != "allowed":
            continue
        gold = set(q["features"]["table_names"]) & r.tables
        got = {d["id"] for _, d in r.search(q["question"]) if d["kind"] == "table"}
        by_level.setdefault(q["level"], []).append(len(gold & got) / len(gold))
        for t in gold - got:
            misses[t] = misses.get(t, 0) + 1
    allv = [v for vs in by_level.values() for v in vs]
    print(f"table recall over {len(allv)} allowed questions: {100 * sum(allv) / len(allv):.0f}%  "
          f"(top {r.quota['table']} tables)")
    for l in sorted(by_level):
        vs = by_level[l]
        print(f"  L{l}: {100 * sum(vs) / len(vs):.0f}%  (n={len(vs)})")
    print("most often missed:", ", ".join(f"{t} ({n})" for t, n in
                                         sorted(misses.items(), key=lambda x: -x[1])[:8]))


def verify(paths: list[str]) -> bool:
    """Does the search return exactly the documents recorded in earlier runs?

    Every run of rag / rag_role stores the ids of the retrieved documents
    ("retrieved").  If the search gives the same documents for every question,
    the stored prompts - and therefore the results - are reproduced exactly.
    """
    from pathlib import Path as P
    if not paths:
        runs = sorted((EVAL / "runs").glob("*_rag*_*.jsonl"))
        paths = [str(p) for p in runs if ".rescored" not in p.name]
    if not paths:
        print("no rag / rag_role runs in eval/runs; give the .jsonl files as arguments")
        return False
    r = Retriever()
    cache: dict[str, list[str]] = {}
    ok_all = True
    for path in paths:
        recs = [json.loads(l) for l in P(path).read_text(encoding="utf-8").splitlines() if l.strip()]
        recs = [x for x in recs if x.get("retrieved")]
        diff = []
        for x in recs:
            if x["question"] not in cache:
                cache[x["question"]] = [d["id"] for _, d in r.search(x["question"])]
            if cache[x["question"]] != x["retrieved"]:
                diff.append(x["id"])
        ok_all &= not diff and bool(recs)
        print(f"{P(path).name}: {len(recs) - len(diff)}/{len(recs)} questions with the same documents"
              + (f"  DIFFERENT: {', '.join(diff)}" if diff else ""))
    print("OK: the knowledge base reproduces the documents of the runs" if ok_all
          else "NOT the same documents as in the runs")
    return ok_all


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "build":
        build()
    elif len(sys.argv) >= 2 and sys.argv[1] == "recall":
        recall()
    elif len(sys.argv) >= 2 and sys.argv[1] == "verify":
        sys.exit(0 if verify(sys.argv[2:]) else 1)
    elif len(sys.argv) >= 3 and sys.argv[1] == "search":
        for score, d in Retriever().search(" ".join(sys.argv[2:])):
            print(f"{score:.3f}  {d['kind']:7}  {d['id']:24}  {d['text'].splitlines()[0][:70]}")
    else:
        print(__doc__)
