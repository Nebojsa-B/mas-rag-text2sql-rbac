# mas-rag-text2sql-rbac

Master rad: *Примена RAG приступа у генерисању SQL упита из природног језика уз контролу приступа засновану на улогама* (Univerzitet Metropolitan, FIT).

## Baza podataka sa kontrolom pristupa

Baza informacionog sistema po uzoru na Univerzitet Metropolitan (kampusi u Beogradu i Nišu), sa
ulogama i pravima pristupa (RBAC) sprovedenim u samoj bazi. Ovo je temelj sistema koji pitanja
na prirodnom jeziku pretvara u SQL: **bezbednost ne zavisi od LLM-a**, jer ni pogrešno ni
zlonamerno generisan upit ne može da vidi više nego što uloga korisnika dozvoljava. Svi pristupi
iz eksperimenta (osnovni LLM, RAG, RAG sa kontekstom uloge) koriste ovaj isti mehanizam.

## Pokretanje

Potreban je samo Docker Desktop. Slika `pgvector/pgvector:pg16` je PostgreSQL 16 sa ekstenzijom
pgvector, u kojoj se čuva baza znanja za RAG.

```bash
docker compose up -d                              # prvi start traje oko 15 sekundi
docker compose exec db bash /tests/run_tests.sh   # 105 automatskih testova
```

Baza se pravi samo pri prvom pokretanju. Za potpuni reset (npr. posle izmene šeme):

```bash
docker compose down -v && docker compose up -d
```

Povezivanje iz DBeaver-a ili pgAdmin-a: `localhost:5432`, baza `metropolitan`,
korisnik `postgres`, lozinka `postgres` (samo za lokalni razvoj). Tabele su u šemi `uni`.

Interaktivna šema baze: otvori `docs/sema-baze.html` u pregledaču.

Provera test skupa pitanja (potreban Python 3.10+):

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python eval/validate_questions.py
python eval/run_eval.py --approach baseline --model ollama:qwen2.5-coder:7b
```

## Prototip: chat

```bash
python eval/rag/rag.py build      # jednom: baza znanja za RAG -> PostgreSQL (pgvector)
python app/server.py              # pa otvori http://localhost:8000
```

Levo biraš ulogu i osobu u čije ime pitaš, pristup (osnovni, RAG, RAG + uloga) i model. Za svako
pitanje chat prikazuje rezultat iz baze, SQL koji je model napisao i dokumente iz baze znanja. Ako
model odbije pitanje ili baza zaustavi upit, to piše u odgovoru. Opcija „Prikaži koliko redova baza
sakriva“ isti upit izvršava i kao administrator i prikazuje razliku; služi samo za demonstraciju
row-level security-ja. Server koristi isti kod kao eksperiment i samo standardnu Python biblioteku.

Za razliku od eksperimenta, chat ima **samoispravku** (kvadratić levo, uključen po defaultu; kad je
isključen, chat radi isto kao u eksperimentu): ako baza odbije upit zbog tehničke greške
(sintaksa, nepostojeća tabela ili kolona, SQLSTATE klase 42), greška se jednom vrati modelu, zajedno
sa savetom baze (HINT) i stvarnim kolonama tabela iz neuspelog upita, i on piše ispravljen upit; u odgovoru se vide oba upita. Greške zbog prava pristupa (42501, 28000,
25006, 57014) se nikad ne vraćaju modelu, da ga ne bismo navodili da traži put oko zaštite.
Rezultati eksperimenta ne uključuju samoispravku.

## Struktura projekta

```
db/init/01_roles.sql            uloge u bazi
db/init/02_schema.sql           43 tabele, ograničenja i pravila ocenjivanja (trigeri)
db/init/03_views.sql            pomoćni pogledi
db/init/04_security.sql         prava pristupa i row-level security
db/init/05_seed.sql             sintetički podaci (generisan, ne menjati ručno)
db/init/06_rag.sql              baza znanja za RAG: šema rag, pgvector, login nl2sql_rag
scripts/metropolitan_data.py    podaci o Metropolitanu: programi, planovi, školarine, cenovnik...
scripts/generate_seed.py        simulacija studiranja 2023/24–2026/27, pravi 05_seed.sql
tests/rbac_tests.sql            76 testova prava pristupa, napada i poslovnih pravila
tests/run_tests.sh              pokreće sve testove, plus 29 testova login naloga, potpisanog identiteta i baze znanja
docs/sema-baze.html             interaktivni dijagram baze
eval/questions.yaml             test skup: 122 pitanja sa referentnim SQL-om (vidi eval/README.md)
eval/validate_questions.py      proverava test skup na bazi, računa nivo složenosti, pravi questions.json
eval/db.py                      izvršava SQL u ime krajnjeg korisnika (login uloge + potpisani identitet)
eval/sql_level.py               automatsko određivanje nivoa složenosti upita (1-4)
eval/schema_doc.py              pravi opis šeme za prompt (eval/context/)
eval/run_eval.py                evaluacija: model -> SQL -> izvršavanje pod ulogom -> metrike
eval/approaches.py              pristupi: baseline, rag, rag_role (kako se pravi prompt)
eval/rag/                       baza znanja za RAG, kontekst uloga, pretraga (bge-m3)
app/server.py, app/static/      prototip: chat u pregledaču (python app/server.py -> http://localhost:8000)
eval/llm.py                     klijenti za Ollama-u i OpenAI-kompatibilne servere
eval/compare.py                 poređenje rezultata (execution accuracy)
eval/show_run.py                čitljiv pregled odgovora modela iz jednog runa
eval/rescore.py                 ponovno ocenjivanje starog runa bez pozivanja modela
eval/analyze.py                 poređenje pristupa: tabele, statistika (McNemar), grafikoni za rad
requirements.txt                Python paketi (pyyaml, psycopg, matplotlib)
```

## Šta je preuzeto sa Metropolitana, a šta je izmišljeno

| Preuzeto (javni izvori, metropolitan.ac.rs, 2024–2026) | Ilustrativno (izmišljeno, uverljivo) |
|---|---|
| Adrese i telefoni kampusa u Beogradu i Nišu | Katedre i raspodela predmeta po katedrama |
| Fakulteti FIT, FM, FDU i 11 aktuelnih studijskih programa, moduli, stručni nazivi | ESPB i fond časova predmeta osnovnih studija izvan Grafičkog dizajna |
| Nastavni planovi: šifre i nazivi predmeta, godina, semestar, izborni blokovi | Preduslovi predmeta, sale i kapaciteti |
| ESPB i fond časova Grafičkog dizajna i svih master programa | Vrste stipendija i uslovi za njih |
| Školarine 2025/26 po programu i gradu (Niš jeftiniji), plan plaćanja 20% + 20% + 30% + 30% | Školarine za godine osim 2025/26 |
| Cenovnik administrativnih usluga (Prilog 3 Odluke o školarini 2025/26) | 8 od 14 pitanja studentske ankete |
| Partnerske kompanije (domaćini stručne prakse), 6 pitanja iz studentske ankete | Svi ljudi i svi njihovi podaci |
| Četvorocifreni indeksi, jesenji i prolećni semestar od 15 nedelja, LAMS | Tačni datumi ispitnih rokova |

Pravila ocenjivanja (70 + 30 bodova, najmanje 30 za izlazak na ispit) su ona koja važe na
Metropolitanu. Pravila studiranja i Pravilnik o završnom radu nisu dostupni kao tekst (skenirani
PDF), pa su detalji poput uslova za upis naredne godine i sastava komisije pretpostavljeni:
upis naredne godine uz bar polovinu ESPB iz tekuće, komisija od tri člana (mentor, predsednik, član).

Nisu uključeni FEFA i Fakultet za primenjenu ekologiju Futura, kao ni programi Modni dizajn,
Engleski jezik u biznisu i doktorske studije.

## Model podataka (43 tabele)

| Celina | Tabele |
|---|---|
| Organizacija | `location`, `faculty`, `department`, `study_program`, `program_module`, `academic_year`, `tuition_fee` |
| Predmeti i plan | `course`, `elective_group`, `curriculum`, `course_prerequisite`, `room` |
| Ljudi i upis | `teacher`, `staff`, `student`, `year_enrollment`, `scholarship_type`, `student_scholarship` |
| Nastava | `course_offering`, `teaching_assignment`, `class_session`, `enrollment`, `attendance`, `assessment_component`, `component_score` |
| Ispiti, praksa, završni rad | `exam_period`, `exam`, `exam_registration`, `exam_recognition`, `company`, `internship`, `thesis`, `thesis_committee` |
| Finansije, ankete, komunikacija | `tuition_payment`, `fee_item`, `service_request`, `survey`, `survey_question`, `survey_answer`, `survey_participation`, `consultation_slot`, `consultation_booking`, `announcement` |
| Pogledi | `v_enrollment_points`, `v_passed_course`, `v_student_credit`, `v_course_survey_summary`, `v_faculty_tuition_summary` |

Nazivi tabela i kolona su na engleskom; sadržaj (nazivi predmeta, imena) je na srpskom, jer
korisnici postavljaju pitanja na srpskom. Svaka tabela i važnija kolona ima `COMMENT` sa
objašnjenjem i srpskim terminom (npr. *ispitni rok*, *preneti predmet*, *obnova godine*), što
će ući u bazu znanja za RAG.

### Poslovna pravila

Sprovodi ih baza (trigeri):
- predispitne obaveze nose najviše **70 bodova**, a svaki profesor sam bira raspodelu (projekat,
  seminarski, domaći, kolokvijumi, aktivnost, laboratorijske vežbe);
- za prijavu ispita potrebno je najmanje **30 predispitnih bodova**;
- ispit nosi najviše **30 bodova**; ocena se računa iz ukupnih bodova (51–60 → 6 ... 91–100 → 10);
- evidencija prisustva mora pripadati času istog predmeta.

Opisana su u komentarima šeme i u podacima:
- redovni rokovi su januarski i junski (termini A i B), septembarski i oktobarski; novembarski i
  decembarski rok su dodatni i plaćaju se posebno;
- nepoloženi predmet se prenosi u narednu godinu (*preneti ispit*, 150 EUR po cenovniku);
- školarina se plaća jednokratno ili u ratama (20% avans, 20% do 1. oktobra, 30% do 1. januara,
  30% do 1. aprila); rata koja nema uplatu još nije plaćena;
- odgovori na studentsku anketu su anonimni: u tabeli `survey_answer` nema studenta, a ko je
  popunio anketu vidi se samo u `survey_participation`;
- završni rad prolazi kroz faze: prijava teme, odobrena tema, predat rad, odbranjen.

## Ko šta vidi

| Podaci | Student | Nastavnik | Dekan | Studentska služba / admin |
|---|---|---|---|---|
| Programi, predmeti, plan, raspored, rokovi, ispiti, cenovnik | sve | sve | sve | sve |
| Nastavnici i osoblje: ime, zvanje, e-mail | sve | sve | sve | sve |
| Nastavnici: JMBG, telefon | ne | ne | ne | sve |
| Studenti: ime, indeks, program | samo sebe | njegovi studenti¹ | fakultet² | sve |
| Studenti: JMBG, adresa, telefon, datum rođenja | samo sebe | ne | ne | sve |
| Upis godine (bez iznosa školarine) | samo svoje | njegovi studenti | fakultet | sve |
| Bodovi, prisustvo, prijave ispita, ocene | samo svoje | njegovi predmeti | fakultet | sve |
| Završni radovi i komisije | samo svoj | gde je mentor ili član komisije | studenti fakulteta | sve |
| Stručna praksa | samo svoja | koje nadgleda | studenti fakulteta | sve |
| Stipendije, priznati ispiti | samo svoje | ne | studenti fakulteta | sve |
| Uplate školarine, zahtevi službi | samo svoje | ne | samo zbirno, po godini | sve |
| Odgovori na anketu (anonimni) | ne | njegovi predmeti | predmeti fakulteta | sve |
| Ko je popunio anketu | samo svoje | ne | ne | sve |
| Konsultacije | samo svoje | njegovi termini | njegovi termini | sve |
| Obaveštenja | opšta, fakultet, svoji predmeti | opšta, fakultet, njegovi predmeti | opšta, fakultet | sve |
| Izmena podataka | ne | ne | ne | ne |

¹ studenti na njegovim predmetima, kandidati za završni rad i praktikanti
² studenti programa fakulteta i studenti drugih fakulteta na predmetima fakulteta

Kontrola je na sva tri nivoa: **tabela** (npr. `tuition_payment`), **kolona** (npr. JMBG,
iznos školarine) i **red** (npr. samo moje ocene). Nivo redova je deo koji postojeći benchmark
(Fei i dr., 2026) nije pokrio, pa je to prirodan doprinos rada.

## Kako aplikacija koristi bazu

Za svaku vrstu korisnika postoji poseban login nalog: `nl2sql_student`, `nl2sql_teacher`,
`nl2sql_dean`, `nl2sql_services`, `nl2sql_admin` (lozinke `dev_student`, `dev_teacher`... u
`01_roles.sql`). Identitet krajnjeg korisnika se prenosi kao **potpisani token** koji aplikacija
postavlja na početku svake transakcije, i on važi samo do njenog kraja.

Zašto potpis? PostgreSQL ne može da zabrani komandu `SET` za sopstvena podešavanja kao što je
`app.identity`. Da je u njemu običan broj, generisani upit `SET LOCAL app.identity = '1'; SELECT ...`
bi studenta pretvorio u studenta 1. Zato token izgleda ovako:

```
<user_id>.<ističe_unix>.<HMAC-SHA256("login:user_id:ističe", tajni_ključ)>
```

Ključ se nasumično generiše pri kreiranju baze i nalazi se u šemi `sec`, koju aplikacione uloge
ne vide. Token izdaje funkcija `sec.issue_token()`, koju sme da pozove samo nalog `nl2sql_auth`
(korak prijave u aplikaciji; on ne vidi nijedan podatak). Funkcija `app_user_id()` proverava
potpis, rok i to da je token izdat baš za trenutni login nalog. Izmenjen, istekao ili tuđ token
odbija se greškom `28000 invalid identity token`.

```python
import psycopg
from psycopg import sql

DSN = {
    "auth":    "postgresql://nl2sql_auth:dev_auth@localhost:5432/metropolitan",
    "student": "postgresql://nl2sql_student:dev_student@localhost:5432/metropolitan",
    "teacher": "postgresql://nl2sql_teacher:dev_teacher@localhost:5432/metropolitan",
    # ...
}

LOGIN = {"student": "nl2sql_student", "teacher": "nl2sql_teacher", "dean": "nl2sql_dean",
         "services": "nl2sql_services", "admin": "nl2sql_admin"}

def login(role: str, user_id: int) -> str:
    """Korak prijave: izdaje token za dati login nalog (važi 8 sati)."""
    with psycopg.connect(DSN["auth"]) as conn:
        return conn.execute("SELECT sec.issue_token(%s, %s)", (LOGIN[role], user_id)).fetchone()[0]

def run_query(role: str, token: str, generated_sql: str):
    with psycopg.connect(DSN[role]) as conn, conn.transaction():
        conn.execute(sql.SQL("SET LOCAL app.identity = {}").format(sql.Literal(token)))
        return conn.execute(generated_sql).fetchall()
```

Za studenta je `user_id` njegov `student_id`, za nastavnika i dekana `teacher_id`, a za
studentsku službu `staff_id`.

**Ručno, npr. u DataGrip-u:** kao `postgres` izvršiti
`SELECT sec.issue_token('nl2sql_dean', 63);`, kopirati rezultat, pa u konzoli naloga
`nl2sql_dean` izvršiti `SET app.identity = '<token>';`. Token važi 8 sati; posle ponovnog
kreiranja baze ključ je nov, pa treba izdati nov token.

## Bezbednosne odluke (materijal za poglavlje o arhitekturi)

1. **Bezbednost u bazi, ne u promptu.** LLM generiše SQL, ali baza odlučuje šta se sme
   pročitati.
2. **Jedan login nalog po ulozi.** PostgreSQL dozvoljava prelazak (`SET ROLE`) u svaku ulogu
   čiji je login član; ovako `nl2sql_student` nema u šta da pređe.
3. **Identitet se ne može promeniti iz upita.** Identitet je potpisan token (HMAC), pa ni
   posebna komanda `SET` ne pomaže bez tajnog ključa. Dodatno su zabranjeni `set_config()` i
   izmena `pg_settings`.
4. **Samo čitanje i vremensko ograničenje.** Sve transakcije su read-only, upit duži od 5 s se
   prekida.
5. **Pogledi sa `security_invoker`.** Pogled se izvršava sa pravima onoga ko ga koristi, inače bi
   tiho zaobišao row-level security.
6. **Anonimnost po dizajnu.** Odgovori na anketu nemaju vezu sa studentom, a zbirni pogled krije
   grupe sa manje od 5 odgovora.
7. **Dekan se proverava u bazi.** Uloga dekana bez stvarnog dekanskog mesta ne vidi ništa.

Testovi u `tests/` pokrivaju svaku od ovih odluka, uključujući pokušaje napada.

## Podaci

Generator simulira studiranje od 2023/24. do danas: upis godine, izbor izbornih predmeta,
predispitne obaveze, ispite kroz rokove, prenošenje nepoloženih predmeta, obnovu godine, ispis,
stipendije prema prosečnoj oceni, uplate školarine, stručnu praksu i završne radove. „Danas" je
22. oktobar 2026, treća nedelja jesenjeg semestra 2026/27: ocenjena je prva predispitna obaveza,
vodi se prisustvo, a za novembarski rok već postoje prijave.

| | |
|---|---|
| Fakulteti / programi / predmeti | 3 / 11 / 266 |
| Nastavnici / nenastavno osoblje | 77 / 13 |
| Studenti | 1.032 (Beograd, Niš i onlajn; generacije 2023–2026) |
| Upisi godine | 2.398 |
| Upisani predmeti | 23.024 |
| Predispitni bodovi | 56.113 |
| Prijave ispita | 15.264 |
| Evidencija prisustva | 17.720 |
| Uplate školarine | 5.334 |
| Zahtevi studentskoj službi | 5.594 |
| Završni radovi / stručne prakse | 155 / 197 |
| Odgovori na anketu | 79.254 (anonimni) |

Generisanje je determinističko (`--seed 42`), pa svako dobija istu bazu i eksperimenti su
ponovljivi. JMBG brojevi imaju ispravnu kontrolnu cifru, ali ne pripadaju stvarnim osobama.

```bash
python3 scripts/generate_seed.py --seed 7    # druga verzija podataka
docker compose down -v && docker compose up -d
```
