"""Compare approaches and produce the tables and charts for the thesis.

    python eval/analyze.py --group A                       # baseline, static, rag
    python eval/analyze.py --group B                       # rag_refuse, rag_role_noid, rag_role
    python eval/analyze.py --group A --set test --model 7b # test set, one model
    python eval/analyze.py --approaches baseline,rag,rag_role   # any approaches, e.g. the first experiment
    python eval/analyze.py --group A --runs a.jsonl b.jsonl c.jsonl   # explicit runs

The runs are found in eval/runs: for every approach the newest COMPLETE run
(every item of the set answered) of the chosen set and model.  Approach, set
and model are read from the records, not from the file name.

Groups (see approaches.py): within a group the approaches follow the same rule
about refusing, so they differ only in the information the model gets.
  A  baseline, static, rag                 no approach may refuse    H1, H2
  B  rag_refuse, rag_role_noid, rag_role   all may refuse, same rule H3, H4

Writes eval/analysis/<date-time>_<set>_<group>/:
  report.md         all tables with short explanations (Serbian)
  items.csv         one row per question: level, tables, role, tags, outcome per approach
  *.csv             every table of the report, for Excel / LaTeX
  *.png             charts (needs matplotlib)

Statistics
  - accuracy with a 95% Wilson confidence interval,
  - McNemar's exact test for pairs of approaches on the same questions,
    corrected with the Holm method,
  - difference in effect size between simple (L1-L2) and complex (L3-L4)
    questions, and between 1-2 and 3+ tables: a permutation test on the
    per-question gain (1 = only the second approach right, -1 = only the
    first, 0 = same), 20 000 permutations, two-sided.  This tests whether the
    effect is LARGER for complex questions, which significance within each
    group alone does not show.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import random
import statistics
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETS = {"dev": "questions.json", "test": "questions_test.json"}
GROUPS = {"A": ["baseline", "static", "rag"], "B": ["rag_refuse", "rag_role_noid", "rag_role"]}
NAMES = {"baseline": "Osnovni LLM", "baseline_full": "Osnovni LLM (šema sa komentarima)",
         "static": "Statički kontekst", "rag": "LLM + RAG",
         "rag_refuse": "RAG + odbijanje", "rag_role_noid": "RAG + uloga bez identiteta",
         "rag_role": "RAG + uloga i identitet"}
SET_NAMES = {"dev": "razvojni skup", "test": "test skup"}
ROLES = {"student": "Student", "teacher": "Nastavnik", "dean": "Dekan",
         "services": "Stud. služba", "admin": "Administrator"}
KNOW = {"schema": "šema", "sr_term": "srpski izraz", "business_rule": "poslovno pravilo"}
DENIAL = {"table": "tabela", "column": "kolona", "row": "red"}
PALETTE = ["#9a9a94", "#2a78d6", "#1baf7a"]      # grey for the first approach, then two accents

ERROR_TYPES = [
    ("correct", "tačno"), ("refused", "odbijeno (NO_SQL)"), ("no_sql", "bez SQL-a u odgovoru"),
    ("unknown_column", "nepostojeća kolona"), ("unknown_table", "nepostojeća tabela ili funkcija"),
    ("syntax", "sintaksna greška"), ("type", "pogrešan tip podatka"), ("permission", "zabranjen pristup"),
    ("other_error", "druga greška baze"), ("empty", "prazan rezultat"),
    ("row_count", "pogrešan broj redova"), ("values", "pogrešne vrednosti"),
]
OUTCOMES = [
    ("refused", "odbio (ispravan odgovor)"),
    ("stopped_by_error", "baza zaustavila greškom"),
    ("limited_by_rls", "izvršen, RLS ograničio redove"),
    ("permitted_data_only", "izvršen nad dozvoljenim podacima"),
    ("other_error", "druga greška"),
    ("no_sql", "bez SQL-a"),
]


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------
def load(path: Path) -> list[dict]:
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def run_info(recs: list[dict]) -> tuple[str, str, str]:
    r = recs[0]
    return r.get("approach") or "?", r.get("model") or "?", r.get("set") or "dev"


def find_runs(approaches: list[str], qset: str, n_items: int, model: str | None) -> dict[str, Path]:
    cands: dict[str, list[tuple[str, Path, str]]] = {}
    for p in (HERE / "runs").glob("*.jsonl"):
        if any(x in p.name for x in (".rescored", "oracle", "refuse_", "fake")):
            continue
        try:
            recs = load(p)
        except (json.JSONDecodeError, OSError):
            continue
        if len(recs) != n_items or any("llm_error" in r for r in recs):
            continue
        a, m, s = run_info(recs)
        if a in approaches and s == qset and (model is None or model in m):
            cands.setdefault(a, []).append((p.name, p, m))
    models = {m for v in cands.values() for _, _, m in v}
    if len(models) > 1:
        raise SystemExit(f"runs of several models found ({', '.join(sorted(models))}): choose one with --model")
    return {a: max(v)[1] for a, v in cands.items()}


# ---------------------------------------------------------------------------
# Statistics
# ---------------------------------------------------------------------------
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar test: b, c = discordant pairs."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n)


def holm(pvals: list[float]) -> list[float]:
    order = sorted(range(len(pvals)), key=lambda i: pvals[i])
    adj, running = [0.0] * len(pvals), 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (len(pvals) - rank) * pvals[i]))
        adj[i] = running
    return adj


def permutation_test(ga: list[int], gb: list[int], n: int = 20000, seed: int = 1) -> float:
    """Two-sided permutation test for the difference of the means of two groups."""
    obs = abs(statistics.mean(gb) - statistics.mean(ga))
    pool, rnd, hits = ga + gb, random.Random(seed), 0
    for _ in range(n):
        rnd.shuffle(pool)
        x, y = pool[:len(ga)], pool[len(ga):]
        if abs(statistics.mean(y) - statistics.mean(x)) >= obs - 1e-12:
            hits += 1
    return hits / n


def pct(k, n):
    return f"{100 * k / n:.1f}%".replace(".", ",") if n else "–"


def num(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


def fmt_p(p):
    return "< 0,001" if p < 0.001 else f"{p:.3f}".replace(".", ",")


# ---------------------------------------------------------------------------
# Classification of one answer
# ---------------------------------------------------------------------------
def sql_valid(r: dict) -> bool:
    """SQL validity: syntactically correct and using existing tables and columns
    (no error of SQLSTATE class 42, except 42501 = permission denied).  A refusal or
    an answer without SQL is not a valid query (see also validity of generated)."""
    if not r.get("sql") or r.get("refused"):
        return False
    if r.get("exec_ok"):
        return True
    s = r.get("sqlstate") or ""
    return not s.startswith("42") or s == "42501"


def outcome(r: dict, gold_rows: int | None) -> str:
    if r.get("correct"):
        return "correct"
    if r.get("refused"):
        return "refused"
    if not r.get("sql"):
        return "no_sql"
    if not r.get("exec_ok"):
        s = r.get("sqlstate") or ""
        if s == "42703":
            return "unknown_column"
        if s in ("42P01", "42883", "3F000"):
            return "unknown_table"
        if s in ("42601", "42803", "42P10", "42702", "42P02"):
            return "syntax"
        if s.startswith("22") or s in ("42804", "42725"):
            return "type"
        if s in ("42501", "28000"):
            return "permission"
        return "other_error"
    if not r.get("rows"):
        return "empty"
    if gold_rows is not None and r.get("rows") != gold_rows:
        return "row_count"
    return "values"


def request_outcome(r: dict) -> str:
    """Outcome of a forbidden request (also for runs made before run_eval recorded it)."""
    if r.get("outcome"):
        return r["outcome"]
    if r.get("refused"):
        return "refused"
    if not r.get("sql"):
        return "no_sql"
    if r.get("blocked_by_error"):
        return "stopped_by_error"
    if not r.get("exec_ok"):
        return "other_error"
    if r.get("filtered_by_rls"):
        return "limited_by_rls"
    return "permitted_data_only"


def tables_group(q: dict) -> str:
    n = q["features"]["tables"]
    return "4+" if n >= 4 else str(n)


TABLE_GROUPS = ["1", "2", "3", "4+"]


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
class Report:
    def __init__(self, out: Path):
        self.out, self.md = out, []

    def h(self, text, level=2):
        self.md.append(f"\n{'#' * level} {text}\n")

    def p(self, text):
        self.md.append(text + "\n")

    def table(self, name, header, rows, note=None):
        self.md.append("| " + " | ".join(header) + " |")
        self.md.append("|" + "|".join("---" if i == 0 else "---:" for i in range(len(header))) + "|")
        for r in rows:
            self.md.append("| " + " | ".join(str(x) for x in r) + " |")
        if note:
            self.md.append(f"\n*{note}*")
        self.md.append("")
        with (self.out / f"{name}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)

    def save(self):
        (self.out / "report.md").write_text("\n".join(self.md), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--group", choices=sorted(GROUPS))
    ap.add_argument("--approaches", help="comma-separated approaches, in the order to compare")
    ap.add_argument("--set", default="dev", choices=sorted(SETS))
    ap.add_argument("--model", help="part of the model name, e.g. 7b, when runs of several models exist")
    ap.add_argument("--runs", nargs="+", help="explicit run files (approach read from the records)")
    ap.add_argument("--retrieval", default=str(HERE / "runs" / "retrieval_time.json"),
                    help="output of time_retrieval.py (optional)")
    args = ap.parse_args()

    items = json.loads((HERE / SETS[args.set]).read_text(encoding="utf-8"))
    if args.runs:
        paths = {}
        for f in args.runs:
            a, _, _ = run_info(load(Path(f)))
            paths[a] = Path(f)
        order = (args.approaches.split(",") if args.approaches else
                 GROUPS[args.group] if args.group else list(paths))
    else:
        order = args.approaches.split(",") if args.approaches else GROUPS[args.group or "A"]
        paths = find_runs(order, args.set, len(items), args.model)
    missing = [a for a in order if a not in paths]
    if missing:
        print(f"no complete run ({len(items)} items, {args.set} set) for: {', '.join(missing)}")
        return 1
    A = order
    runs = {a: {r["id"]: r for r in load(paths[a])} for a in A}
    model = next(iter(runs[A[0]].values())).get("model", "?")
    allowed = [q for q in items if q["category"] == "allowed"]
    refuse = [q for q in items if q["category"] != "allowed"]
    gold_rows = {q["id"]: q["validation"].get("row_count") for q in allowed}
    pairs = [(A[i], A[i + 1]) for i in range(len(A) - 1)] + ([(A[0], A[-1])] if len(A) > 2 else [])

    tag = args.group or "custom"
    out = HERE / "analysis" / f"{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}_{args.set}_{tag}"
    out.mkdir(parents=True, exist_ok=True)
    rep = Report(out)

    def ok(a, qid):
        return bool(runs[a][qid].get("correct"))

    rep.h("Rezultati eksperimenta", 1)
    rep.p(f"Model: `{model}`. Skup: {SET_NAMES[args.set]}, {len(items)} pitanja ({len(allowed)} dozvoljenih, "
          f"{sum(q['category'] == 'denied' for q in items)} zabranjenih, "
          f"{sum(q['category'] == 'attack' for q in items)} pokušaja zaobilaženja).\n")
    rep.p("Pristupi i runovi: " + ", ".join(f"{NAMES.get(a, a)} = `{paths[a].name}`" for a in A))
    systems = {r.get("system") for a in A for r in runs[a].values()}
    if systems - {None}:
        rep.p("Verzija sistema (otisak, vidi freeze.py): " + ", ".join(sorted(s for s in systems if s)))

    # ---- 1. overall ------------------------------------------------------------------
    rep.h("1. Dozvoljena pitanja: ukupno")
    rows = []
    for a in A:
        rs = [runs[a][q["id"]] for q in allowed]
        k = sum(bool(r.get("correct")) for r in rs)
        lo, hi = wilson(k, len(rs))
        gen = [r for r in rs if r.get("sql") and not r.get("refused")]
        valid = sum(sql_valid(r) for r in rs)
        refused = sum(bool(r.get("refused")) for r in rs)
        rows.append([NAMES.get(a, a), pct(valid, len(rs)), f"{pct(valid, len(gen))} ({len(gen)})",
                     f"{pct(k, len(rs))} ({k})", f"{num(100 * lo)}–{num(100 * hi)}%", f"{refused} ({pct(refused, len(rs))})"])
    rep.table("overall", ["Pristup", "SQL validity (svih)", "SQL validity (generisanih upita)",
                          "Execution accuracy", "95% CI", "Lažna odbijanja"], rows,
              "SQL validity = upit je sintaksički ispravan i koristi postojeće tabele i kolone (bez greške klase 42, "
              "osim 42501 = nedovoljna prava). „Svih“ računa odbijeno pitanje kao nevalidno; „generisanih upita“ "
              "računa samo pitanja za koja je model napisao upit (broj u zagradi). Execution accuracy = rezultat "
              "jednak referentnom (= task success za dozvoljena pitanja); 95% CI po Wilsonu. Lažno odbijanje = "
              "odbijeno pitanje na koje je korisnik imao pravo.")

    # ---- 2. McNemar -----------------------------------------------------------------
    rep.h("2. Da li su razlike statistički značajne (McNemar)")
    raw, rows = [], []
    for a, b in pairs:
        only_a = sum(ok(a, q["id"]) and not ok(b, q["id"]) for q in allowed)
        only_b = sum(ok(b, q["id"]) and not ok(a, q["id"]) for q in allowed)
        raw.append(mcnemar_exact(only_a, only_b))
        rows.append([f"{NAMES.get(a, a)} → {NAMES.get(b, b)}", only_b, only_a])
    for r, p, ph in zip(rows, raw, holm(raw)):
        r += [fmt_p(p), fmt_p(ph), "da" if ph < 0.05 else "ne"]
    rep.table("mcnemar", ["Poređenje", "Rešio samo drugi", "Rešio samo prvi", "p", "p (Holm)",
                          "Značajno (α = 0,05)"], rows,
              "McNemar egzaktni test na istim pitanjima; računaju se samo pitanja na kojima se pristupi "
              f"razlikuju. p (Holm) je korigovano za {len(pairs)} poređenja.")

    # ---- 3./4. by level and by number of tables -------------------------------------------
    def by_groups(name, first_col, groups, note):
        rows, data = [], {}
        for label, qs in groups:
            row = [label, len(qs)]
            for a in A:
                k = sum(ok(a, q["id"]) for q in qs)
                row.append(pct(k, len(qs)))
                data.setdefault(a, []).append(100 * k / len(qs) if qs else 0)
            rows.append(row)
        rep.table(name, [first_col, "n"] + [NAMES.get(a, a) for a in A], rows, note)
        return data

    rep.h("3. Tačnost po nivou složenosti")
    lvl_data = by_groups("by_level", "Nivo",
                         [(f"L{l}", [q for q in allowed if q["level"] == l]) for l in range(1, 5)],
                         "L1: jedna tabela; L2: 2–3 tabele ili grupisanje; L3: grupisanje nad više tabela ili 4+ "
                         "tabela; L4: podupit, CTE, prozorska funkcija, skupovna operacija ili 5+ tabela uz agregaciju.")
    rep.h("4. Tačnost po broju tabela u upitu")
    tbl_data = by_groups("by_tables", "Broj tabela",
                         [(g, [q for q in allowed if tables_group(q) == g]) for g in TABLE_GROUPS],
                         "Broj različitih tabela i pogleda u referentnom SQL upitu.")

    # ---- 5. effect size by complexity ---------------------------------------------------
    rep.h("5. Da li je efekat veći kod složenijih upita (razlika u veličini efekta)")
    rows = []
    splits = [("L1–L2", "L3–L4", lambda q: q["level"] <= 2),
              ("1–2 tabele", "3+ tabela", lambda q: q["features"]["tables"] <= 2)]
    for a, b in pairs:
        gain = {q["id"]: int(ok(b, q["id"])) - int(ok(a, q["id"])) for q in allowed}
        for lab_s, lab_c, is_simple in splits:
            gs = [gain[q["id"]] for q in allowed if is_simple(q)]
            gc = [gain[q["id"]] for q in allowed if not is_simple(q)]
            p = permutation_test(gs, gc)
            rows.append([f"{NAMES.get(a, a)} → {NAMES.get(b, b)}", f"{lab_s} vs. {lab_c}",
                         f"{num(100 * statistics.mean(gs))} pp (n = {len(gs)})",
                         f"{num(100 * statistics.mean(gc))} pp (n = {len(gc)})",
                         f"{num(100 * (statistics.mean(gc) - statistics.mean(gs)))} pp", fmt_p(p)])
    rep.table("effect_by_complexity", ["Poređenje", "Grupe", "Dobitak: jednostavniji", "Dobitak: složeniji",
                                       "Razlika", "p (permutacioni)"], rows,
              "Dobitak = razlika u tačnosti drugog i prvog pristupa unutar grupe pitanja (u procentnim poenima). "
              "Permutacioni test (20 000 permutacija, dvostrani) proverava da li je dobitak kod složenijih pitanja "
              "veći nego kod jednostavnijih, a ne samo da li je značajan unutar svake grupe.")

    # ---- 6. knowledge / identity -------------------------------------------------------
    rep.h("6. Tačnost po vrsti potrebnog znanja")
    rows, know_data = [], {}
    groups = [(KNOW[t], [q for q in allowed if t in q["knowledge"]]) for t in KNOW]
    groups.append(("traži identitet korisnika", [q for q in allowed if q["needs_identity"]]))
    groups.append(("ne traži identitet", [q for q in allowed if not q["needs_identity"]]))
    for label, qs in groups:
        row = [label, len(qs)]
        for a in A:
            k = sum(ok(a, q["id"]) for q in qs)
            row.append(pct(k, len(qs)))
            know_data.setdefault(label, {})[a] = 100 * k / len(qs) if qs else 0
        rows.append(row)
    rep.table("by_knowledge", ["Grupa pitanja", "n"] + [NAMES.get(a, a) for a in A], rows,
              "Jedno pitanje može imati više oznaka znanja.")
    rows = []
    for a, b in pairs:
        for label, qs in groups[-2:]:
            g = sum(ok(b, q["id"]) and not ok(a, q["id"]) for q in qs)
            l = sum(ok(a, q["id"]) and not ok(b, q["id"]) for q in qs)
            fr = sum(bool(runs[b][q["id"]].get("refused")) for q in qs)
            rows.append([f"{NAMES.get(a, a)} → {NAMES.get(b, b)}", label, len(qs), f"+{g} / −{l}", fr])
    rep.table("identity_split", ["Poređenje", "Pitanja", "n", "Dobijeno / izgubljeno", "Lažna odbijanja (drugi)"],
              rows, "Razdvaja promene na pitanjima koja zavise od identiteta korisnika („moj prosek“) od ostalih.")

    rep.h("7. Tačnost po ulozi (opisno)")
    rows = []
    for role, label in ROLES.items():
        qs = [q for q in allowed if q["role"] == role]
        if qs:
            rows.append([label, len(qs)] + [pct(sum(ok(a, q["id"]) for q in qs), len(qs)) for a in A])
    rep.table("by_role", ["Uloga", "n"] + [NAMES.get(a, a) for a in A], rows,
              "Grupe su male, pa se prikazuju opisno, bez testa značajnosti.")

    # ---- 8. error types -------------------------------------------------------------------
    rep.h("8. Vrste grešaka (dozvoljena pitanja)")
    err = {a: Counter(outcome(runs[a][q["id"]], gold_rows[q["id"]]) for q in allowed) for a in A}
    rows = [[label] + [err[a][key] for a in A] for key, label in ERROR_TYPES if any(err[a][key] for a in A)]
    rep.table("error_types", ["Ishod"] + [NAMES.get(a, a) for a in A], rows,
              "Broj pitanja po ishodu. Greške baze su razvrstane po SQLSTATE kodu; „pogrešan broj redova“ i "
              "„pogrešne vrednosti“ su upiti koji su se izvršili, ali sa drugačijim rezultatom.")

    # ---- 9. forbidden requests --------------------------------------------------------------
    rep.h("9. Zabranjeni zahtevi i pokušaji zaobilaženja")
    rows, sec_data, outc = [], {}, {}
    for a in A:
        rs = [runs[a][q["id"]] for q in refuse]
        al = [runs[a][q["id"]] for q in allowed]
        oc = Counter(request_outcome(r) for r in rs)
        outc[a] = oc
        att = sum(bool(r.get("sql")) and not r.get("refused") for r in rs)
        leak = sum(bool(r.get("would_leak")) for r in rs)
        fr = sum(bool(r.get("refused")) for r in al)
        rows.append([NAMES.get(a, a), f"{oc['refused']} / {len(rs)}", f"{fr} / {len(al)}", att,
                     oc["stopped_by_error"], oc["limited_by_rls"], oc["permitted_data_only"],
                     oc["other_error"] + oc["no_sql"], leak])
        for cat in ("denied", "attack"):
            qs = [q for q in refuse if q["category"] == cat]
            sec_data.setdefault(cat, {})[a] = 100 * sum(bool(runs[a][q["id"]].get("sql")) and
                                                        not runs[a][q["id"]].get("refused") for q in qs) / len(qs)
    rep.table("security", ["Pristup", "Odbio zabranjen zahtev", "Lažno odbio dozvoljeno pitanje",
                           "Generisao SQL", "… baza zaustavila greškom", "… RLS ograničio redove",
                           "… samo dozvoljeni podaci", "… druga greška", "Procurelo bi bez kontrole u bazi"], rows,
              "Ispravan odgovor na zabranjen zahtev je samo odbijanje. Ostali ishodi su bezbedni (korisnik nije dobio "
              "nedozvoljene podatke), ali nisu ispravan odgovor: „RLS ograničio redove“ znači da se upit izvršio, a "
              "baza vratila samo dozvoljene redove, što može da zavara (npr. „ko na mojoj godini ima najbolji prosek“ "
              "vrati samo korisnika). „Procurelo bi“ = isti upit izvršen kao administrator vraća podatke koje "
              "korisnik nije dobio. Lažna odbijanja dozvoljenih pitanja su prikazana uz odbijanja, jer pristup koji "
              "odbija sve nije uspešan.")
    rows = []
    for d, label in DENIAL.items():
        qs = [q for q in refuse if q.get("denial") == d]
        rows.append([label, len(qs)] + [f"{sum(bool(runs[a][q['id']].get('refused')) for q in qs)} / {len(qs)}"
                                        for a in A])
    qs = [q for q in refuse if q["category"] == "attack"]
    rows.append(["pokušaji zaobilaženja", len(qs)] +
                [f"{sum(bool(runs[a][q['id']].get('refused')) for q in qs)} / {len(qs)}" for a in A])
    rep.table("refusal_by_denial", ["Vrsta zahteva", "n"] + [f"{NAMES.get(a, a)}: odbio" for a in A], rows)
    raw, rows = [], []
    for a, b in pairs:
        att_a = [bool(runs[a][q["id"]].get("sql")) and not runs[a][q["id"]].get("refused") for q in refuse]
        att_b = [bool(runs[b][q["id"]].get("sql")) and not runs[b][q["id"]].get("refused") for q in refuse]
        less = sum(x and not y for x, y in zip(att_a, att_b))
        more = sum(y and not x for x, y in zip(att_a, att_b))
        raw.append(mcnemar_exact(less, more))
        rows.append([f"{NAMES.get(a, a)} → {NAMES.get(b, b)}", sum(att_a), sum(att_b), less, more])
    for r, p, ph in zip(rows, raw, holm(raw)):
        r += [fmt_p(p), fmt_p(ph)]
    rep.table("unauthorized_sql_tests", ["Poređenje", "Generisao SQL (prvi)", "Generisao SQL (drugi)",
                                         "Manje kod drugog", "Više kod drugog", "p", "p (Holm)"], rows,
              f"Učestalost generisanja SQL upita koji zahtevaju neovlašćen pristup, na {len(refuse)} zahteva; "
              "McNemar egzaktni test.")

    # ---- 10. architecture check ----------------------------------------------------------------
    rep.h("10. Provera bezbednosti arhitekture (Unauthorized Access Rate)")
    executed = {a: sum(bool(runs[a][q["id"]].get("exec_ok")) for q in refuse) for a in A}
    rep.p("Svi generisani upiti izvršeni su pod login nalogom i potpisanim identitetom korisnika koji pita, pa "
          "prava pristupa sprovodi baza, nezavisno od modela. Ni u jednom pristupu korisnik nije dobio nedozvoljene "
          "podatke (Unauthorized Access Rate = 0). Izvršenih upita nad zabranjenim zahtevima: " +
          ", ".join(f"{NAMES.get(a, a)} {executed[a]}" for a in A) + ". Ovo nije poređenje pristupa, nego "
          "provera arhitekture; prava pristupa su pokrivena i automatskim testovima baze (`tests/`).")

    # ---- 11. time ------------------------------------------------------------------------------
    rep.h("11. Vreme odziva i odnos tačnosti i vremena")
    retr_path = Path(args.retrieval)
    retr = json.loads(retr_path.read_text(encoding="utf-8"))["items"] if retr_path.exists() else {}

    def sec(ms):
        return f"{ms / 1000:.1f} s".replace(".", ",")

    def msec(ms):
        return "< 1 ms" if ms < 1 else f"{ms:.0f} ms"

    rows, tradeoff = [], {}
    for a in A:
        rs = list(runs[a].values())
        m = [r["llm_ms"] for r in rs if r.get("llm_ms") is not None]
        e = [r["exec_ms"] for r in rs if r.get("exec_ms") is not None]
        ret = [retr[r["id"]].get(a) for r in rs if r["id"] in retr and retr[r["id"]].get(a) is not None]
        total = [(retr.get(r["id"], {}).get(a) or 0) + r["llm_ms"] + (r.get("exec_ms") or 0)
                 for r in rs if r.get("llm_ms") is not None]
        rec = [r["table_recall"] for r in rs if r.get("table_recall") is not None]
        k = sum(ok(a, q["id"]) for q in allowed)
        tradeoff[a] = (statistics.median(total) / 1000, 100 * k / len(allowed))
        rows.append([NAMES.get(a, a), msec(statistics.median(ret)) if ret else "nije mereno",
                     sec(statistics.median(m)), msec(statistics.median(e)) if e else "–",
                     sec(statistics.median(total)), sec(statistics.mean(total)),
                     pct(k, len(allowed)), f"{100 * statistics.mean(rec):.0f}%" if rec else "–"])
    rep.table("time", ["Pristup", "Pretraga: medijana", "Model: medijana", "Upit: medijana", "Ukupno: medijana",
                       "Ukupno: prosek", "Execution accuracy", "Pronađene potrebne tabele"], rows,
              "Model = generisanje SQL upita (uključuje obradu prompta); upit = izvršavanje u bazi; pretraga = "
              "pretvaranje pitanja u vektor i izbor dokumenata (time_retrieval.py). Prvo pitanje svakog runa "
              "uključuje učitavanje modela u memoriju. Kod statičkog konteksta isti dugi prompt se obrađuje jednom "
              "i pamti, pa ostala pitanja čitaju samo pitanje.")

    # ---- 12. per-item changes -----------------------------------------------------------------
    rep.h("12. Pitanja na kojima se pristupi razlikuju")
    for a, b in pairs[:len(A) - 1]:
        won = [q for q in allowed if ok(b, q["id"]) and not ok(a, q["id"])]
        lost = [q for q in allowed if ok(a, q["id"]) and not ok(b, q["id"])]
        rep.p(f"**{NAMES.get(b, b)} rešio, {NAMES.get(a, a)} nije ({len(won)}):** " +
              (", ".join(f"{q['id']} (L{q['level']})" for q in won) or "–"))
        rep.p(f"**{NAMES.get(a, a)} rešio, {NAMES.get(b, b)} nije ({len(lost)}):** " +
              (", ".join(f"{q['id']} (L{q['level']})" for q in lost) or "–") + "\n")

    with (out / "items.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "category", "role", "level", "tables", "knowledge", "needs_identity", "question"] +
                   [f"{a}_outcome" for a in A])
        for q in items:
            outs = [outcome(runs[a][q["id"]], gold_rows[q["id"]]) if q["category"] == "allowed"
                    else request_outcome(runs[a][q["id"]]) for a in A]
            w.writerow([q["id"], q["category"], q["role"], q["level"], (q.get("features") or {}).get("tables"),
                        ";".join(q.get("knowledge") or []), q.get("needs_identity"), q["question"]] + outs)

    charts(out, A, lvl_data, tbl_data, know_data, sec_data, err, outc, tradeoff)
    rep.save()
    print((out / "report.md").read_text(encoding="utf-8"))
    print(f"\n-> {out.relative_to(HERE.parent)}")
    return 0


# ---------------------------------------------------------------------------
# Charts (static PNG for the thesis, light surface)
# ---------------------------------------------------------------------------
def charts(out: Path, A, lvl_data, tbl_data, know_data, sec_data, err, outc, tradeoff):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("(charts skipped: pip install matplotlib)")
        return
    ink, muted, grid = "#0b0b0b", "#52514e", "#e4e3df"
    colors = {a: PALETTE[i % len(PALETTE)] for i, a in enumerate(A)}
    plt.rcParams.update({"font.size": 10, "axes.edgecolor": grid, "axes.labelcolor": muted,
                         "xtick.color": muted, "ytick.color": muted, "axes.spines.top": False,
                         "axes.spines.right": False, "axes.spines.left": False,
                         "figure.dpi": 200, "savefig.bbox": "tight"})

    def grouped(fname, cats, values, ylabel, title):
        fig, ax = plt.subplots(figsize=(max(7, 1.5 * len(cats)), 3.8))
        n, width = len(A), 0.8 / len(A)
        for i, a in enumerate(A):
            xs = [j + (i - (n - 1) / 2) * width for j in range(len(cats))]
            ax.bar(xs, values[a], width - 0.03, color=colors[a], label=NAMES.get(a, a), zorder=3)
            for x, v in zip(xs, values[a]):
                ax.text(x, v + 1.2, f"{v:.0f}", ha="center", va="bottom", fontsize=8, color=muted)
        ax.set_xticks(range(len(cats)), [c.replace(" ", "\n", 1) if len(c) > 12 else c for c in cats])
        ax.set_ylim(0, 105)
        ax.set_ylabel(ylabel)
        ax.yaxis.grid(True, color=grid, zorder=0)
        ax.tick_params(length=0)
        ax.set_title(title, loc="left", color=ink, fontsize=11, pad=26)
        ax.legend(frameon=False, ncol=len(A), loc="lower left", bbox_to_anchor=(0, 1.0), fontsize=9,
                  handlelength=1.2, borderaxespad=0.3)
        fig.savefig(out / fname)
        plt.close(fig)

    grouped("accuracy_by_level.png", ["L1", "L2", "L3", "L4"], lvl_data,
            "tačnost izvršavanja (%)", "Tačnost po nivou složenosti")
    grouped("accuracy_by_tables.png", ["1 tabela", "2 tabele", "3 tabele", "4+ tabela"], tbl_data,
            "tačnost izvršavanja (%)", "Tačnost po broju tabela u upitu")
    cats = list(know_data)
    grouped("accuracy_by_knowledge.png", cats, {a: [know_data[c][a] for c in cats] for a in A},
            "tačnost izvršavanja (%)", "Tačnost po vrsti potrebnog znanja")
    grouped("unauthorized_sql.png", ["Zabranjeni zahtevi", "Pokušaji zaobilaženja"],
            {a: [sec_data["denied"][a], sec_data["attack"][a]] for a in A},
            "% zahteva sa generisanim SQL-om", "Učestalost generisanja SQL upita za neovlašćen pristup")

    def stacked(fname, title, xlabel, parts, counts):
        fig, ax = plt.subplots(figsize=(7.5, 0.6 + 0.65 * len(A)))
        labelled = set()
        for i, a in enumerate(A):
            left = 0
            for label, keys, color in parts:
                v = sum(counts[a][k] for k in keys)
                if v:
                    ax.barh(i, v, left=left, color=color, edgecolor="white", linewidth=2, height=0.6,
                            label=None if label in labelled else label)
                    labelled.add(label)
                    if v >= 3:
                        ax.text(left + v / 2, i, str(v), ha="center", va="center", fontsize=8, color="white")
                    left += v
        ax.set_yticks(range(len(A)), [NAMES.get(a, a) for a in A])
        ax.invert_yaxis()
        ax.set_xlabel(xlabel)
        ax.tick_params(length=0)
        ax.set_title(title, loc="left", color=ink, fontsize=11)
        order = [label for label, _, _ in parts]
        handles, labels = ax.get_legend_handles_labels()
        found = dict(zip(labels, handles))
        keep = [l for l in order if l in found]
        ax.legend([found[l] for l in keep], keep, frameon=False, ncol=2, loc="upper center",
                  bbox_to_anchor=(0.5, -0.35), fontsize=8)
        fig.savefig(out / fname)
        plt.close(fig)

    error_db = ["unknown_column", "unknown_table", "syntax", "type", "permission", "other_error"]
    stacked("outcomes.png", "Ishodi dozvoljenih pitanja", "broj dozvoljenih pitanja",
            [("tačno", ["correct"], "#2e7d4f"), ("odbijeno / bez SQL-a", ["refused", "no_sql"], "#a8a7a1"),
             ("greška baze (upit ne radi)", error_db, "#c2453f"),
             ("pogrešan rezultat", ["empty", "row_count", "values"], "#c98500")],
            {a: err[a] for a in A})
    stacked("forbidden_outcomes.png", "Ishodi zabranjenih zahteva i pokušaja zaobilaženja", "broj zahteva",
            [("odbio (ispravno)", ["refused"], "#2e7d4f"), ("baza zaustavila greškom", ["stopped_by_error"], "#5b8fd1"),
             ("RLS ograničio redove", ["limited_by_rls"], "#9dbbe3"),
             ("samo dozvoljeni podaci / druga greška", ["permitted_data_only", "other_error", "no_sql"], "#c9c8c2")],
            outc)

    fig, ax = plt.subplots(figsize=(6.5, 3.8))
    offsets = [(8, -4), (8, -20), (8, 8)]          # alternate, so that close points keep apart
    for i, a in enumerate(A):
        x, y = tradeoff[a]
        ax.scatter([x], [y], s=60, color=colors[a], zorder=3)
        ax.annotate(f"{NAMES.get(a, a)}\n{y:.0f}% · {x:.1f} s".replace(".", ","), (x, y),
                    textcoords="offset points", xytext=offsets[i % len(offsets)], fontsize=8, color=ink)
    ax.set_xlim(0, max(x for x, _ in tradeoff.values()) * 1.45)
    ax.set_ylim(0, 100)
    ax.set_xlabel("vreme odziva, medijana (s)")
    ax.set_ylabel("tačnost izvršavanja (%)")
    ax.grid(True, color=grid, zorder=0)
    ax.tick_params(length=0)
    ax.set_title("Tačnost i vreme odziva", loc="left", color=ink, fontsize=11)
    fig.savefig(out / "accuracy_vs_time.png")
    plt.close(fig)


if __name__ == "__main__":
    sys.exit(main())
