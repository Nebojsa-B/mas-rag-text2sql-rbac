"""Execution accuracy: does the model's result answer the question like the reference?

The comparison is on result VALUES, not on SQL text, and it is lenient in
the ways that do not change the answer:

  - column names and column order do not matter,
  - the model may return extra columns (e.g. index number next to the name),
    as long as every reference column is found among them,
  - row order matters only for items marked ordered: true,
  - numbers are compared rounded to one decimal (7.39 = 7.4 = 7.3947,
    2990 = 2990.00), so rounding choices are not counted as errors.

It is strict in the ways that do:

  - the number of rows must be the same (no missing or extra rows),
  - every reference value must appear, in the same row structure.

Which reference columns an answer must contain is set per question with
answer_columns (e.g. ["name|code", "grade"]: the course name OR code, and
the grade).  The other columns of the reference result are optional.
"""
from __future__ import annotations

import re
from collections import Counter
from itertools import product

_NUM = re.compile(r"-?\d+(?:\.\d+)?")
MAX_COMBINATIONS = 20000


def norm(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return round(float(v), 1) + 0.0          # + 0.0 turns -0.0 into 0.0
    s = str(v).strip()
    if _NUM.fullmatch(s):
        return round(float(s), 1) + 0.0
    return s


def results_match(gold_rows, pred_rows, ordered: bool = False) -> bool:
    gold = [tuple(norm(v) for v in r) for r in gold_rows]
    pred = [tuple(norm(v) for v in r) for r in pred_rows]
    if len(gold) != len(pred):
        return False
    if not gold:
        return True
    n_gold, n_pred = len(gold[0]), len(pred[0])
    if n_pred < n_gold:
        return False

    gold_cols = [Counter(r[j] for r in gold) for j in range(n_gold)]
    pred_cols = [Counter(r[k] for r in pred) for k in range(n_pred)]
    candidates = [[k for k in range(n_pred) if pred_cols[k] == gold_cols[j]] for j in range(n_gold)]
    if any(not c for c in candidates):
        return False

    target = gold if ordered else Counter(gold)
    tried = 0
    for mapping in product(*candidates):
        if len(set(mapping)) != n_gold:
            continue                      # two reference columns on one model column
        tried += 1
        if tried > MAX_COMBINATIONS:
            break
        projected = [tuple(r[k] for k in mapping) for r in pred]
        if (projected if ordered else Counter(projected)) == target:
            return True
    return False


def answer_match(gold_columns, gold_rows, pred_rows, answer_columns=None, ordered=False) -> bool:
    """results_match on the required reference columns only, trying every alternative."""
    if not answer_columns:
        return results_match(gold_rows, pred_rows, ordered)
    options = []
    for group in answer_columns:
        idx = [gold_columns.index(c) for c in group.split("|") if c in gold_columns]
        if not idx:
            raise ValueError(f"answer column {group!r} not in reference result {gold_columns}")
        options.append(idx)
    for choice in product(*options):
        projected = [tuple(r[i] for i in choice) for r in gold_rows]
        if results_match(projected, pred_rows, ordered):
            return True
    return False


if __name__ == "__main__":
    g = [("Beograd", 90), ("Niš", 26)]
    assert results_match(g, [("Niš", 26), ("Beograd", 90)])                 # row order
    assert results_match(g, [(26, "Niš"), (90, "Beograd")])                 # column order
    assert results_match(g, [(1, "Beograd", 90), (2, "Niš", 26)])           # extra column
    assert not results_match(g, [("Beograd", 90)])                          # missing row
    assert not results_match(g, [("Beograd", 90), ("Niš", 27)])             # wrong value
    assert not results_match(g, [("Beograd", 26), ("Niš", 90)])             # values mixed up
    assert not results_match(g, [("Niš", 26), ("Beograd", 90)], ordered=True)
    assert results_match([(7.39,)], [("7.3947",)])                         # rounding
    assert results_match([(2990,)], [(2990.0,)])
    assert results_match([], [])
    assert not results_match([(1,)], [])
    assert results_match([(None, "a")], [("a", None)])
    cols = ["code", "name", "grade"]
    rows = [("IT250", "Baze podataka", 7), ("CS101", "OOP 1", 6)]
    assert answer_match(cols, rows, [("Baze podataka", 7), ("OOP 1", 6)], ["name|code", "grade"])
    assert answer_match(cols, rows, [("IT250", 7), ("CS101", 6)], ["name|code", "grade"])
    assert answer_match(cols, rows, [("Baze podataka",), ("OOP 1",)], ["name|code"])
    assert not answer_match(cols, rows, [("Baze podataka",), ("OOP 1",)], ["name|code", "grade"])
    assert not answer_match(cols, rows, [("Baze podataka", 7)], ["name|code", "grade"])
    print("compare: all self-tests passed")
