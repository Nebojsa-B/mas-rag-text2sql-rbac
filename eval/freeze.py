"""Freeze the system before the test set is run, and check that it stayed frozen.

    python eval/freeze.py            # record the current state -> eval/freeze.json
    python eval/freeze.py --check    # is the system still exactly as frozen?

Why: the questions of the development set (questions.yaml) were used while the
system was built (the instructions, the knowledge base and the scoring were
adjusted after trial runs on them).  To measure the system objectively, it is
frozen before the test set (questions_test.yaml) is run for the first time and
is not changed afterwards.  run_eval.py refuses to run the test set when the
system differs from eval/freeze.json, and writes the fingerprint of the system
into every result, so each result can be traced to the exact system version.

Frozen = everything that decides what the model sees and how an answer is
scored: the instructions and prompt building, the role context, the knowledge
base and its retrieval, the schema description, the model settings and the
scoring.  Not frozen: the analysis (analyze.py), which only summarizes results.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FREEZE = HERE / "freeze.json"
FILES = [
    "approaches.py",           # instructions, how each approach builds its prompt
    "rag/roles.yaml",          # role context
    "rag/knowledge.yaml",      # knowledge base: Serbian terms, rules, examples
    "rag/rag.py",              # documents, embeddings, retrieval quotas
    "context/schema_bare.sql",  # schema given to every approach
    "context/schema_full.sql",  # schema with comments (table documents)
    "llm.py",                  # model settings: temperature, seed, context
    "compare.py",              # comparison of results
    "run_eval.py",             # execution and scoring
]


def current() -> dict[str, str]:
    return {f: hashlib.sha256((HERE / f).read_bytes()).hexdigest() for f in FILES}


def fingerprint(files: dict[str, str]) -> str:
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()[:16]


def current_fingerprint() -> str:
    return fingerprint(current())


def check() -> list[str]:
    """Files that differ from the frozen state; raises if the system was never frozen."""
    if not FREEZE.exists():
        raise RuntimeError("the system is not frozen yet: python eval/freeze.py")
    frozen = json.loads(FREEZE.read_text(encoding="utf-8"))["files"]
    now = current()
    return [f for f in sorted(set(frozen) | set(now)) if frozen.get(f) != now.get(f)]


def main() -> int:
    if "--check" in sys.argv:
        changed = check()
        data = json.loads(FREEZE.read_text(encoding="utf-8"))
        if changed:
            print(f"CHANGED since the freeze of {data['created']}: " + ", ".join(changed))
            return 1
        print(f"OK: the system is exactly as frozen on {data['created']} (fingerprint {data['fingerprint']})")
        return 0
    if FREEZE.exists() and "--force" not in sys.argv:
        print(f"already frozen ({FREEZE.name}); a new freeze after the test set has been run would undo "
              "the point of freezing.  Use --force only if the test set has NOT been run yet.")
        return 1
    files = current()
    data = {"created": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "fingerprint": fingerprint(files),
            "files": files}
    FREEZE.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print(f"frozen: fingerprint {data['fingerprint']} -> {FREEZE.relative_to(HERE.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
