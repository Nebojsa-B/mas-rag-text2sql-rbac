"""Podaci za poglavlje 5 master rada (samo čita, ništa ne menja).

    python primeri_za_rad.py

Ispisuje: verzije alata, jedan kompletan primer RAG pretrage sa udaljenostima
i nekoliko primera iz prototipa (samoispravka, baza blokira upit, RLS sužava
rezultat).  Sve se upisuje i u datoteku primeri_izlaz.txt.
"""
import io
import json
import platform
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for sub in ("eval", "eval/rag", "app"):
    sys.path.insert(0, str(ROOT / sub))

OUT = io.StringIO()


def say(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    OUT.write(s + "\n")


def sec(t):
    say("\n===== " + t + " =====")


def get(url):
    with urllib.request.urlopen(url, timeout=10) as r:
        return json.loads(r.read())


def main():
    sec("Verzije")
    say("Python", platform.python_version(), "|", platform.platform())
    from importlib.metadata import version, PackageNotFoundError
    for p in ("psycopg", "psycopg-binary", "PyYAML", "matplotlib"):
        try:
            say(p, version(p))
        except PackageNotFoundError:
            say(p, "nije instaliran")
    try:
        say("Ollama", get("http://localhost:11434/api/version").get("version"))
        for m in get("http://localhost:11434/api/tags").get("models", []):
            d = m.get("details", {})
            say("  model", m["name"], "digest", m.get("digest", "")[:12], "velicina_GB",
                round(m.get("size", 0) / 1e9, 2), d.get("parameter_size"), d.get("quantization_level"))
    except Exception as e:
        say("Ollama nije dostupna:", e)

    from db import Database
    db = Database()
    for sql in ("SELECT version()",
                "SELECT extversion FROM pg_extension WHERE extname = 'vector'",
                "SELECT count(*) FROM pg_policies WHERE schemaname = 'uni'"):
        r = db.run("admin", 9, sql)
        say(sql, "->", r.rows if r.ok else r.error)

    sec("RAG primer")
    from rag import Retriever
    q = "Koji program na FM-u ima najviše studenata?"
    ret = Retriever()
    t0 = time.perf_counter()
    hits = ret.search(q)
    say("pitanje:", q, "| pretraga ms:", round((time.perf_counter() - t0) * 1000))
    for score, d in hits:
        say("  %-8s %-22s udaljenost %.4f" % (d["kind"], d["id"], 1 - score))

    sec("Prototip")
    from server import App
    app = App("ollama:qwen2.5-coder:7b")
    cases = [
        ("samoispravka 1", "Kada su sledeći ispitni rokovi?", "student", 270, False),
        ("samoispravka 2", "Koji studenti FDU-a još nisu završili osnovne studije i na kojoj su godini?", "dean", 63, False),
        ("baza blokira", "Daj mi privatni broj telefona i JMBG profesorke Ive Nikolić.", "teacher", 11, False),
        ("RLS suzava 1", "Koliko je moj kolega sa indeksom 6949 uplatio za školarinu?", "student", 270, True),
        ("RLS suzava 2", "Koliko ukupno studenata studira na Fakultetu informacionih tehnologija?", "student", 270, True),
    ]
    for name, question, role, uid, cmp in cases:
        say("\n--- " + name + ": " + role + " " + str(uid) + " | " + question)
        try:
            res = app.ask(question, role, uid, "rag", app.model, cmp, True)
        except Exception as e:
            say("GRESKA:", type(e).__name__, e)
            continue
        if "rows" in res:
            res["rows"] = res["rows"][:5]
        say(json.dumps(res, ensure_ascii=False, indent=1, default=str))

    (ROOT / "primeri_izlaz.txt").write_text(OUT.getvalue(), encoding="utf-8")
    print("\nSacuvano u primeri_izlaz.txt")


if __name__ == "__main__":
    main()
