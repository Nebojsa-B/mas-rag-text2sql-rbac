#!/usr/bin/env python3
"""
Generates synthetic data for the Univerzitet Metropolitan database.

Output: db/init/05_seed.sql (PostgreSQL COPY blocks, loaded by psql).

Reference data (programs, curricula, tuition, price list, campuses, partner
companies) comes from metropolitan_data.py; see that file for what is real
and what is illustrative.  All people and their records are synthetic.

The simulation walks through the academic years 2023/24 - 2026/27 and, for
every student, enrolls the year, picks electives, scores pre-exam
obligations, takes exams across the exam periods, carries failed courses
over, decides on the next year (advance / repeat / drop out), and handles
internships and final theses.  "Today" is 22 October 2026, early in the
fall semester of 2026/27.

Deterministic: the same seed always produces the same database.
Uses only the Python standard library.

Usage:  python3 scripts/generate_seed.py [--seed 42] [--out db/init/05_seed.sql]
"""

import argparse
import datetime as dt
import random
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import metropolitan_data as M  # noqa: E402

D = dt.date
TODAY = D(2026, 10, 22)
ACADEMIC_YEARS = [2023, 2024, 2025, 2026]
CURRENT_YEAR = 2026
SEMESTER_START = {2023: D(2023, 10, 2), 2024: D(2024, 10, 7), 2025: D(2025, 10, 6), 2026: D(2026, 10, 5)}
INDEX_START = {2023: 5650, 2024: 6190, 2025: 6735, 2026: 7280}

MALE_NAMES = ["Marko", "Nikola", "Stefan", "Luka", "Lazar", "Aleksa", "Filip", "Nemanja", "Uroš", "Miloš",
              "Vuk", "Đorđe", "Mihajlo", "Andrej", "Dušan", "Petar", "Jovan", "Ognjen", "Vladimir", "Milan",
              "Bogdan", "Strahinja", "Veljko", "Pavle", "Igor", "Dejan", "Bojan", "Zoran", "Goran", "Aleksandar",
              "Ivan", "Danilo", "Vasilije", "Matija", "Relja", "Lav", "Teodor", "Kosta", "Sava", "Dimitrije"]
FEMALE_NAMES = ["Milica", "Jovana", "Ana", "Marija", "Teodora", "Anđela", "Katarina", "Jelena", "Sara", "Nina",
                "Tamara", "Ivana", "Aleksandra", "Dunja", "Mina", "Tijana", "Kristina", "Nevena", "Sofija", "Isidora",
                "Maja", "Dragana", "Snežana", "Vesna", "Bojana", "Sanja", "Jasmina", "Gordana", "Tatjana", "Natalija",
                "Lena", "Petra", "Hana", "Ema", "Iva", "Vanja", "Andrijana", "Marina", "Danijela", "Ksenija"]
LAST_NAMES = ["Jovanović", "Petrović", "Nikolić", "Marković", "Đorđević", "Stojanović", "Ilić", "Stanković",
              "Pavlović", "Milošević", "Popović", "Kostić", "Mitić", "Đokić", "Ristić", "Todorović", "Živković",
              "Simić", "Lazić", "Stefanović", "Kovačević", "Janković", "Milenković", "Vasić", "Radovanović",
              "Savić", "Tomić", "Obradović", "Zdravković", "Pešić", "Lukić", "Filipović", "Antić", "Bogdanović",
              "Cvetković", "Mladenović", "Vuković", "Gajić", "Perić", "Ivanović", "Krstić", "Aleksić", "Babić",
              "Rakić", "Trajković", "Spasić", "Veljković", "Ćirić", "Šarić", "Matić", "Nešić", "Ranđelović",
              "Stamenković", "Veličković", "Jocić", "Mitrović", "Petković", "Dimitrijević", "Ignjatović", "Novaković"]
STREETS = ["Njegoševa", "Karađorđeva", "Vojvode Stepe", "Cara Dušana", "Nemanjina", "Kneza Miloša",
           "Vuka Karadžića", "Svetog Save", "Kralja Petra", "Bulevar oslobođenja", "Takovska",
           "Hajduk Veljkova", "Majke Jugovića", "Gavrila Principa", "Zmaj Jovina", "Jug Bogdanova",
           "Nikole Tesle", "Desanke Maksimović", "Branka Radičevića", "Cara Lazara", "Obrenovićeva",
           "Vizantijski bulevar", "Bulevar Nemanjića", "Generala Milojka Lešjanina"]
# home town -> JMBG region code
CITIES = {"Beograd": 71, "Niš": 73, "Novi Sad": 80, "Kragujevac": 72, "Subotica": 82, "Zrenjanin": 85,
          "Pančevo": 86, "Smederevo": 76, "Šabac": 77, "Valjevo": 77, "Kraljevo": 78, "Čačak": 78,
          "Kruševac": 78, "Užice": 79, "Leskovac": 74, "Vranje": 74, "Pirot": 73, "Zaječar": 75,
          "Sombor": 81, "Aleksinac": 73, "Prokuplje": 73, "Paraćin": 76, "Jagodina": 76}
HOME_AREA = {"Beograd": ["Beograd"] * 9 + ["Pančevo", "Smederevo", "Novi Sad", "Šabac", "Valjevo", "Čačak"],
             "Niš": ["Niš"] * 7 + ["Leskovac", "Pirot", "Prokuplje", "Aleksinac", "Vranje", "Zaječar", "Kruševac"],
             "online": list(CITIES)}
CONSULTATION_TOPICS = ["Pitanja u vezi sa projektom", "Priprema za kolokvijum", "Domaći zadatak",
                       "Predispitne obaveze", "Izbor teme seminarskog rada", "Pitanja o gradivu sa predavanja",
                       "Uvid u rad", "Završni rad"]
TEMPLATES = {
    "project_heavy": [("Projekat", "project", 40), ("Domaći zadaci", "homework", 20), ("Aktivnost", "activity", 10)],
    "balanced": [("Projekat", "project", 30), ("Domaći zadaci", "homework", 20),
                 ("Kolokvijum", "test", 10), ("Aktivnost", "activity", 10)],
    "two_tests": [("Kolokvijum 1", "test", 15), ("Kolokvijum 2", "test", 15),
                  ("Seminarski rad", "seminar_paper", 20), ("Domaći zadaci", "homework", 15),
                  ("Aktivnost", "activity", 5)],
    "labs": [("Laboratorijske vežbe", "lab", 30), ("Test 1", "test", 15), ("Test 2", "test", 15),
             ("Aktivnost", "activity", 10)],
    "homeworks": [("Domaći zadatak 1", "homework", 10), ("Domaći zadatak 2", "homework", 10),
                  ("Domaći zadatak 3", "homework", 10), ("Projekat", "project", 30), ("Aktivnost", "activity", 10)],
    "studio": [("Praktični radovi", "project", 50), ("Seminarski rad", "seminar_paper", 10),
               ("Aktivnost", "activity", 10)],
    "master": [("Seminarski rad", "seminar_paper", 25), ("Projekat", "project", 35), ("Aktivnost", "activity", 10)],
}
SLOTS = [("09:00", "10:30"), ("10:45", "12:15"), ("12:30", "14:00"), ("14:15", "15:45"),
         ("16:00", "17:30"), ("17:45", "19:15")]


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def ascii_name(s):
    s = s.replace("Đ", "Dj").replace("đ", "dj")
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().replace(" ", "")


def jmbg(rng, birth, region, male):
    """Synthetic JMBG with a valid checksum (DDMMYYY RR BBB K)."""
    while True:
        bbb = rng.randint(0, 499) if male else rng.randint(500, 999)
        base = f"{birth.day:02d}{birth.month:02d}{birth.year % 1000:03d}{region:02d}{bbb:03d}"
        d = [int(c) for c in base]
        s = 7 * (d[0] + d[6]) + 6 * (d[1] + d[7]) + 5 * (d[2] + d[8]) + 4 * (d[3] + d[9]) \
            + 3 * (d[4] + d[10]) + 2 * (d[5] + d[11])
        k = 11 - s % 11
        if k == 10:
            continue
        return base + str(0 if k == 11 else k)


def phone(rng):
    return f"+381 6{rng.randint(0, 6)} {rng.randint(100, 999)} {rng.randint(1000, 9999)}"


def rand_date(rng, start, end, weekdays_only=False):
    while True:
        d = start + dt.timedelta(days=rng.randint(0, max(0, (end - start).days)))
        if not weekdays_only or d.weekday() < 5:
            return d


def clip(x, lo, hi):
    return max(lo, min(hi, x))


def tz(d):
    """UTC offset of Belgrade for a date (approximate DST)."""
    return "+02" if 4 <= d.month <= 10 else "+01"


def copy_value(v):
    if v is None:
        return r"\N"
    if isinstance(v, bool):
        return "t" if v else "f"
    s = str(v)
    return s.replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "\\r")


class Out:
    def __init__(self):
        self.parts = []
        self.counts = {}

    def sql(self, text):
        self.parts.append(text.rstrip() + "\n")

    def copy(self, table, columns, rows):
        rows = list(rows)
        self.counts[table] = len(rows)
        self.parts.append(f"COPY uni.{table} ({', '.join(columns)}) FROM stdin;\n")
        for r in rows:
            self.parts.append("\t".join(copy_value(v) for v in r) + "\n")
        self.parts.append("\\.\n\n")

    def text(self):
        return "".join(self.parts)


def period_window(y, name, term="A"):
    """Exam period dates of academic year y (Oct y - Sep y+1)."""
    w = {
        ("November", "A"): (D(y, 11, 9), D(y, 11, 20)),
        ("December", "A"): (D(y, 12, 7), D(y, 12, 18)),
        ("January", "A"): (D(y + 1, 1, 19), D(y + 1, 1, 30)),
        ("January", "B"): (D(y + 1, 2, 2), D(y + 1, 2, 13)),
        ("June", "A"): (D(y + 1, 6, 8), D(y + 1, 6, 19)),
        ("June", "B"): (D(y + 1, 6, 22), D(y + 1, 7, 3)),
        ("September", "A"): (D(y + 1, 8, 31), D(y + 1, 9, 11)),
        ("October", "A"): (D(y + 1, 9, 21), D(y + 1, 10, 2)),
    }
    return w[(name, term)]


PERIODS = ["November", "December", "January", "June", "September", "October"]
TWO_TERMS = {"January", "June"}


# ---------------------------------------------------------------------------
# generation
# ---------------------------------------------------------------------------
def generate(seed):
    rng = random.Random(seed)
    out = Out()
    out.sql("-- Generated by scripts/generate_seed.py -- do not edit by hand.")
    out.sql(f"-- seed = {seed}; reference data from metropolitan_data.py, all people and records are synthetic.")
    out.sql("SET client_encoding = 'UTF8';\n")

    # ------------------------------------------------------------ catalogue
    loc_id = {city: lid for lid, city, *_ in M.LOCATIONS}
    out.copy("location", ["location_id", "city", "address", "postal_code", "phone"], M.LOCATIONS)
    out.copy("faculty", ["faculty_id", "code", "name", "name_en"], M.FACULTIES)
    dept_id = {code: did for did, _, code, _ in M.DEPARTMENTS}
    dept_fac = {did: fac for did, fac, _, _ in M.DEPARTMENTS}
    out.copy("department", ["department_id", "faculty_id", "code", "name"], M.DEPARTMENTS)

    prog = {p[2]: p for p in M.PROGRAMS}
    prog_id = {p[2]: p[0] for p in M.PROGRAMS}
    out.copy("study_program", ["program_id", "faculty_id", "code", "name", "name_en", "level",
                               "ects_total", "duration_years", "degree_title"], M.PROGRAMS)
    module_id = {m[2]: m[0] for m in M.MODULES}
    module_from = {m[2]: m[5] for m in M.MODULES}
    modules_of = defaultdict(list)
    for m in M.MODULES:
        modules_of[m[1]].append(m[2])
    out.copy("program_module", ["module_id", "program_id", "code", "name", "name_en", "from_year"],
             [(m[0], prog_id[m[1]], m[2], m[3], m[4], m[5]) for m in M.MODULES])

    ay_id = {y: i for i, y in enumerate(ACADEMIC_YEARS, start=1)}
    out.copy("academic_year", ["academic_year_id", "label", "start_date", "end_date", "is_current"],
             [(ay_id[y], f"{y}/{y + 1}", D(y, 10, 1), D(y + 1, 9, 30), y == CURRENT_YEAR) for y in ACADEMIC_YEARS])

    def tuition(pcode, city, y):
        bg, ni = M.TUITION_2025[pcode]
        base = ni if city == "Niš" else bg
        return None if base is None else base + M.TUITION_YEAR_DELTA[y]

    out.copy("tuition_fee", ["program_id", "location_id", "academic_year_id", "annual_fee_eur"],
             [(prog_id[p], loc_id[c], ay_id[y], tuition(p, c, y))
              for p in M.TUITION_2025 for c in ("Beograd", "Niš") for y in ACADEMIC_YEARS
              if tuition(p, c, y) is not None])

    # courses
    course = {}
    rows = []
    for i, (code, name, name_en, ects, hl, hv) in enumerate(M.COURSES, start=1):
        kind = "internship" if code in M.INTERNSHIP_CODES else "thesis" if code in M.THESIS_CODES else "regular"
        if ects is None:
            ects = 4 if kind == "internship" else 10 if kind == "thesis" else 6
        if hl is None:
            hl, hv = (0, 0) if kind != "regular" else (3, 3) if ects >= 8 else (2, 2)
        did = dept_id[M.department_code(code)]
        course[code] = dict(id=i, name=name, ects=ects, kind=kind, dept=did, fac=dept_fac[did])
        rows.append((i, code, name, name_en, ects, hl, hv, kind, did))
    assert len(course) == len(M.COURSES), "duplicate course code"
    out.copy("course", ["course_id", "code", "name", "name_en", "ects", "hours_lecture", "hours_exercise",
                        "course_kind", "department_id"], rows)

    # elective groups + curriculum + per-student plan structure
    eg_rows, cur_rows = [], []
    plan = defaultdict(list)       # (program, module or None, year) -> [(sem, kind, payload)]
    eg_id = 0
    for pcode, mods in M.CURRICULA.items():
        for mcode, years in mods.items():
            mid = module_id.get(mcode)
            for year, sems in years.items():
                for sem, items in sems.items():
                    for it in items:
                        if isinstance(it, tuple):
                            _, gcode, choose, options = it
                            eg_id += 1
                            eg_rows.append((eg_id, prog_id[pcode], mid, gcode, year, sem, choose))
                            for code in options:
                                cur_rows.append((prog_id[pcode], mid, course[code]["id"], year, sem, "elective", eg_id))
                            plan[(pcode, mcode, year)].append((sem, "G", (eg_id, choose, options)))
                        else:
                            cur_rows.append((prog_id[pcode], mid, course[it]["id"], year, sem, "mandatory", None))
                            plan[(pcode, mcode, year)].append((sem, "M", it))
    out.copy("elective_group", ["elective_group_id", "program_id", "module_id", "code", "year_of_study",
                                "semester", "choose_count"], eg_rows)
    out.copy("curriculum", ["program_id", "module_id", "course_id", "year_of_study", "semester", "course_type",
                            "elective_group_id"], cur_rows)
    out.copy("course_prerequisite", ["course_id", "required_course_id"],
             [(course[a]["id"], course[b]["id"]) for a, b in M.PREREQUISITES])

    # rooms
    room_rows = [(i,) + r for i, r in enumerate(M.ROOMS, start=1)]
    rooms_by_loc = defaultdict(list)
    for rid, lid, code, name, rtype, cap in room_rows:
        rooms_by_loc[lid].append(dict(id=rid, type=rtype, cap=cap))
    out.copy("room", ["room_id", "location_id", "code", "name", "room_type", "capacity"], room_rows)

    out.copy("scholarship_type", ["scholarship_type_id", "code", "name", "description", "discount_percent"],
             [(i,) + s for i, s in enumerate(M.SCHOLARSHIP_TYPES, start=1)])
    sch_id = {s[0]: i for i, s in enumerate(M.SCHOLARSHIP_TYPES, start=1)}
    sch_pct = {s[0]: s[3] for s in M.SCHOLARSHIP_TYPES}
    out.copy("fee_item", ["fee_item_id", "code", "name", "amount", "currency"],
             [(i,) + f for i, f in enumerate(M.FEE_ITEMS, start=1)])
    fee_id = {f[0]: i for i, f in enumerate(M.FEE_ITEMS, start=1)}
    out.copy("company", ["company_id", "name", "city", "industry"],
             [(i,) + c for i, c in enumerate(M.COMPANIES, start=1)])
    company_id = {c[0]: i for i, c in enumerate(M.COMPANIES, start=1)}
    out.copy("survey_question", ["question_id", "question_no", "text", "target"],
             [(q[0], q[0], q[1], q[2]) for q in M.SURVEY_QUESTIONS])

    # ------------------------------------------------------------ people
    used_emails, used_jmbg = set(), set()

    def unique_email(base, domain="metropolitan.ac.rs"):
        email, n = f"{base}@{domain}", 1
        while email in used_emails:
            n += 1
            email = f"{base}{n}@{domain}"
        used_emails.add(email)
        return email

    def unique_jmbg(birth, region, male):
        j = jmbg(rng, birth, region, male)
        while j in used_jmbg:
            j = jmbg(rng, birth, region, male)
        used_jmbg.add(j)
        return j

    teachers = []
    profs = defaultdict(list)          # dept -> [teacher dict]
    tas = defaultdict(list)
    niš_depts = {"KSI", "KIT", "KRN", "KRI", "KOP", "KMN", "KMK", "KGD"}
    tid = 0
    for dcode, counts in M.STAFFING.items():
        titles = (["full_professor"] * counts[0] + ["associate_professor"] * counts[1]
                  + ["assistant_professor"] * counts[2] + ["teaching_assistant"] * counts[3])
        for title in titles:
            tid += 1
            male = rng.random() < 0.5
            first = rng.choice(MALE_NAMES if male else FEMALE_NAMES)
            last = rng.choice(LAST_NAMES)
            age = {"full_professor": 56, "associate_professor": 48, "assistant_professor": 41,
                   "teaching_assistant": 29}[title] + rng.randint(-5, 6)
            birth = rand_date(rng, D(2026 - age, 1, 1), D(2026 - age, 12, 28))
            city = "Niš" if dcode in niš_depts and rng.random() < 0.18 else "Beograd"
            hire_lo = 2006 if title != "teaching_assistant" else 2019
            t = dict(id=tid, title=title, dept=dept_id[dcode], loc=loc_id[city], load=0,
                     name=f"{first} {last}", effect=rng.gauss(0, 0.3))
            teachers.append((tid, first, last, title, dept_id[dcode], loc_id[city],
                             unique_email(f"{ascii_name(first)}.{ascii_name(last)}"), phone(rng),
                             unique_jmbg(birth, rng.choice([71, 71, 71, 73, 80, 72]), male),
                             rand_date(rng, D(hire_lo, 9, 1), D(2025, 9, 1))))
            (tas if title == "teaching_assistant" else profs)[dept_id[dcode]].append(t)
    teacher_by_id = {t["id"]: t for lst in list(profs.values()) + list(tas.values()) for t in lst}
    out.copy("teacher", ["teacher_id", "first_name", "last_name", "title", "department_id", "location_id",
                         "email", "phone", "personal_id", "hire_date"], teachers)

    # deans and department heads
    deans = {}
    for did, fac, dcode, _ in M.DEPARTMENTS:
        full = [t for t in profs[did] if t["title"] == "full_professor"]
        head = (full or profs[did])[0]
        out.sql(f"UPDATE uni.department SET head_teacher_id = {head['id']} WHERE department_id = {did};")
        if fac not in deans and full:
            deans[fac] = full[0]["id"]
    for fac, t in deans.items():
        out.sql(f"UPDATE uni.faculty SET dean_teacher_id = {t} WHERE faculty_id = {fac};")
    out.sql("")

    staff = []
    staff_by = defaultdict(list)       # (unit, loc) -> ids
    sid = 0
    for unit, lid, n in M.STAFF_UNITS:
        for _ in range(n):
            sid += 1
            male = rng.random() < 0.35
            first = rng.choice(MALE_NAMES if male else FEMALE_NAMES)
            last = rng.choice(LAST_NAMES)
            staff.append((sid, first, last, unit, lid, unique_email(f"{ascii_name(first)}.{ascii_name(last)}"),
                          f"+381 {'11' if lid == 1 else '18'} {rng.randint(200, 699)} {rng.randint(10, 99)} {rng.randint(10, 99)}"))
            staff_by[(unit, lid)].append(sid)
    out.copy("staff", ["staff_id", "first_name", "last_name", "unit", "location_id", "email", "phone"], staff)

    def services_staff(lid):
        return rng.choice(staff_by[("student_services", lid)])

    # who teaches what (stable per course and campus)
    lecturer_of, assistant_of = {}, {}

    def pick(cands, lid, prefer_local):
        local = [t for t in cands if t["loc"] == lid]
        pool = local if (local and rng.random() < prefer_local) else cands
        t = min(pool, key=lambda x: (x["load"], rng.random()))
        t["load"] += 1
        return t["id"]

    def staff_for(code, lid):
        key = (code, lid)
        if key not in lecturer_of:
            did = course[code]["dept"]
            p_cands = profs[did]
            if lid == loc_id["Niš"] and (code, loc_id["Beograd"]) in lecturer_of and rng.random() < 0.4:
                lecturer_of[key] = lecturer_of[(code, loc_id["Beograd"])]
            else:
                lecturer_of[key] = pick(p_cands, lid, 0.8 if lid == loc_id["Niš"] else 1.0)
            ta_cands = tas[did] or [t for d, lst in tas.items() if dept_fac[d] == dept_fac[did] for t in lst]
            assistant_of[key] = pick(ta_cands, lid, 0.85)
        return lecturer_of[key], assistant_of[key]

    # ------------------------------------------------------------ students
    students = []
    for cohort in ACADEMIC_YEARS:
        batch = []
        for (pcode, city, mode), size in M.COHORT_SIZES.items():
            for _ in range(size):
                batch.append((pcode, city, mode))
        rng.shuffle(batch)
        for k, (pcode, city, mode) in enumerate(batch):
            male = rng.random() < (0.64 if prog[pcode][1] == 1 else 0.38)
            first = rng.choice(MALE_NAMES if male else FEMALE_NAMES)
            last = rng.choice(LAST_NAMES)
            index = str(INDEX_START[cohort] + k)
            age = 19 if prog[pcode][5] == "bachelor" else rng.choice([23, 23, 24, 25, 27, 31])
            birth = rand_date(rng, D(cohort - age - 1, 1, 1), D(cohort - age, 12, 28))
            home = rng.choice(HOME_AREA["online" if mode == "online" else city])
            students.append(dict(
                id=len(students) + 1, index=index, first=first, last=last, male=male,
                jmbg=unique_jmbg(birth, CITIES[home], male), birth=birth,
                email=unique_email(f"{ascii_name(first)}.{ascii_name(last)}.{index}"),
                phone=phone(rng), address=f"{rng.choice(STREETS)} {rng.randint(1, 140)}", home=home,
                prog=pcode, level=prog[pcode][5], fac=prog[pcode][1], cohort=cohort, city=city,
                loc=loc_id[city], mode=mode, skill=clip(rng.gauss(0.66, 0.14), 0.25, 0.97),
                module=None, yos=1, status="active", grad_date=None, next_type="first_time",
                passed=set(), carry=[], choices={}, special=None, last_avg=None, last_ratio=None,
                thesis=None, coursework_done=None,
            ))

    # transfer students with recognized exams
    recognitions = []
    sources = ["Univerzitet u Beogradu – Elektrotehnički fakultet", "Univerzitet u Nišu – Elektronski fakultet",
               "Univerzitet u Novom Sadu – Fakultet tehničkih nauka",
               "Akademija tehničkih strukovnih studija Beograd", "Univerzitet Singidunum",
               "Visoka škola strukovnih studija za informacione i komunikacione tehnologije"]
    for s in students:
        if s["level"] == "bachelor" and s["cohort"] >= 2024 and rng.random() < 0.04:
            y1 = [code for sem, kind, code in plan[(s["prog"], None, 1)]
                  if kind == "M" and course[code]["kind"] == "regular"]
            for code in rng.sample(y1, rng.randint(2, 4)):
                s["passed"].add(code)
                recognitions.append((s["id"], course[code]["id"], rng.choice(sources), course[code]["name"],
                                     rng.choices([6, 7, 8, 9, 10], [15, 25, 30, 20, 10])[0],
                                     rand_date(rng, D(s["cohort"], 10, 5), D(s["cohort"], 10, 31))))

    # ------------------------------------------------------------ containers
    offering_id, offerings, offering_loc = {}, [], {}
    offering_info = {}             # oid -> dict(code, y, sem, lid)
    components = {}
    comp_rows, enroll_rows, score_rows, reg_rows = [], [], [], []
    exam_rows, exam_id = [], {}
    period_id = {}
    for y in ACADEMIC_YEARS:
        for name in PERIODS:
            period_id[(y, name)] = len(period_id) + 1
    ye_rows, schol_rows, pay_rows, req_rows = [], [], [], []
    intern_rows, thesis_rows, committee_rows = [], [], []
    enroll_of_offering = defaultdict(list)    # oid -> [(eid, student)]
    regular_enrollments = []                  # (eid, student, oid, y, sem)
    course_template = {}
    for code, c in course.items():
        if c["kind"] != "regular":
            continue
        if code[2] == "5":
            course_template[code] = "master"
        elif code.startswith("AD"):
            course_template[code] = "studio" if rng.random() < 0.7 else "project_heavy"
        elif code.startswith("NT"):
            course_template[code] = rng.choice(["two_tests", "homeworks"])
        else:
            course_template[code] = rng.choice(["project_heavy", "balanced", "two_tests", "labs", "homeworks"])
    course_difficulty = {code: rng.gauss(0, 0.06) for code in course}
    eid_counter = [0]
    rid_counter = [0]
    xid_counter = [0]
    cid_counter = [0]

    def get_offering(code, y, sem, lid):
        key = (code, y, sem, lid)
        if key in offering_id:
            return offering_id[key]
        oid = len(offerings) + 1
        offering_id[key] = oid
        offerings.append((oid, course[code]["id"], ay_id[y], sem, lid))
        offering_info[oid] = dict(code=code, y=y, sem=sem, lid=lid)
        staff_for(code, lid)
        comps = []
        if course[code]["kind"] == "regular":
            for name, ctype, mx in TEMPLATES[course_template[code]]:
                cid_counter[0] += 1
                comp_rows.append((cid_counter[0], oid, name, ctype, mx))
                comps.append((cid_counter[0], mx))
        components[oid] = comps
        return oid

    def exam_room(lid):
        return rng.choice([r["id"] for r in rooms_by_loc[lid] if r["type"] in ("classroom", "amphitheater", "computer_lab")])

    exam_date_of = {}

    def get_exam(oid, py, pname, term):
        key = (oid, py, pname, term)
        if key not in exam_id:
            xid_counter[0] += 1
            x = xid_counter[0]
            exam_id[key] = x
            start, end = period_window(py, pname, term)
            day = rand_date(rng, start, end, weekdays_only=True)
            exam_date_of[x] = day
            exam_rows.append((x, oid, period_id[(py, pname)], term, day,
                              rng.choice(["09:00", "12:00", "15:00"]), exam_room(offering_info[oid]["lid"])))
        return exam_id[key]

    def request(s, code, on, status="completed", lid=None):
        staff_id = None if status == "submitted" else services_staff(lid or s["loc"])
        done = None
        if status == "completed":
            done = on + dt.timedelta(days=rng.randint(0, 6))
            if done > TODAY:
                status, done = "in_progress", None
        req_rows.append([s["id"], fee_id[code], on, status, staff_id, done])

    def register(s, eid, oid, pre, py, pname, term, level):
        """One exam attempt; returns (passed, grade, date)."""
        x = get_exam(oid, py, pname, term)
        day = exam_date_of[x]
        reg_on = day - dt.timedelta(days=rng.randint(5, 15))
        late = rng.random() < 0.05 and day < TODAY
        if late:
            reg_on = day - dt.timedelta(days=rng.randint(1, 3))
            request(s, "NAKNADNA_PRIJAVA", reg_on)
        rid_counter[0] += 1
        if day >= TODAY:
            reg_on = rand_date(rng, TODAY - dt.timedelta(days=12), TODAY - dt.timedelta(days=1))
            reg_rows.append((rid_counter[0], x, eid, reg_on, False, "registered", None))
            return None, None, day
        if rng.random() < 0.09:
            reg_rows.append((rid_counter[0], x, eid, reg_on, late, "absent", None))
            return False, None, day
        ep = round(30 * clip(level + rng.gauss(0, 0.15), 0, 1))
        passed = pre + ep >= 51
        reg_rows.append((rid_counter[0], x, eid, reg_on, late, "passed" if passed else "failed", ep))
        total = pre + ep
        grade = 10 if total >= 91 else 9 if total >= 81 else 8 if total >= 71 else 7 if total >= 61 else 6
        return passed, (grade if passed else None), day

    def simulate_regular(s, eid, oid, code, y, sem):
        """Returns dict(result=passed|failed|in_progress|registered_nov, grade, date)."""
        level = clip(s["skill"] - course_difficulty[code] + rng.gauss(0, 0.05), 0.05, 0.99)
        comps = components[oid]
        if y == CURRENT_YEAR:
            if sem == "fall" and rng.random() < 0.75:
                c_id, mx = comps[0]
                pts = round(mx * clip(level + rng.gauss(0, 0.12), 0, 1))
                score_rows.append((c_id, eid, pts, rand_date(rng, D(y, 10, 12), TODAY - dt.timedelta(days=1))))
            return dict(result="in_progress")
        g_from, g_to = (D(y, 10, 20), D(y + 1, 1, 15)) if sem == "fall" else (D(y + 1, 3, 1), D(y + 1, 6, 5))
        pre = 0
        for c_id, mx in comps:
            if rng.random() < 0.06 * (1.3 - level):
                continue
            pts = round(mx * clip(level + rng.gauss(0, 0.12), 0, 1))
            pre += pts
            score_rows.append((c_id, eid, pts, rand_date(rng, g_from, g_to)))
        if pre < 30:
            return dict(result="failed")
        seq = (["January", "June", "September", "October"] if sem == "fall"
               else ["June", "September", "October"])
        attempt = level
        for i, pname in enumerate(seq):
            if rng.random() > (0.9 if i == 0 else 0.75):
                continue
            term = ("A" if rng.random() < 0.6 else "B") if pname in TWO_TERMS else "A"
            passed, grade, day = register(s, eid, oid, pre, y, pname, term, attempt)
            if passed:
                return dict(result="passed", grade=grade, date=day)
            attempt += 0.04
        # extra paid periods of the next academic year
        if y + 1 <= CURRENT_YEAR:
            for pname, prob in (("November", 0.35), ("December", 0.25)):
                start, _ = period_window(y + 1, pname)
                if rng.random() > prob:
                    continue
                req_on = start - dt.timedelta(days=rng.randint(8, 20))
                if start >= TODAY:
                    req_on = rand_date(rng, TODAY - dt.timedelta(days=12), TODAY - dt.timedelta(days=1))
                request(s, "ROK_NOV" if pname == "November" else "ROK_DEC", req_on,
                        status="completed" if start < TODAY else "submitted")
                passed, grade, day = register(s, eid, oid, pre, y + 1, pname, "A", attempt)
                if passed is None:
                    return dict(result="registered_nov")
                if passed:
                    return dict(result="passed", grade=grade, date=day)
                attempt += 0.04
        return dict(result="failed")

    def plan_courses(s, year):
        """Courses of a year of study for a student: list of (code, sem)."""
        items = list(plan[(s["prog"], None, year)])
        if s["module"]:
            items += plan[(s["prog"], s["module"], year)]
        result = []
        for sem, kind, payload in items:
            if kind == "M":
                result.append((payload, sem))
            else:
                gid, choose, options = payload
                if gid not in s["choices"]:
                    s["choices"][gid] = rng.sample(options, choose)
                result += [(c, sem) for c in s["choices"][gid]]
        return result

    def choose_scholarship(s, y, etype):
        if etype == "thesis_extension":
            return None
        if etype == "first_time":
            r = rng.random()
            if r < 0.02:
                s["special"] = "SPORT"
            elif r < 0.04:
                s["special"] = "SOCIJALNA"
            elif r < 0.07:
                s["special"] = "PORODICA"
            r = rng.random()
            merit = "IZUZETAN" if r < 0.01 else "ODLICAN" if r < 0.05 else None
            return merit or s["special"]
        avg, ratio = s["last_avg"], s["last_ratio"] or 0
        if avg is not None and avg >= 9.5 and ratio >= 0.9:
            return "IZUZETAN"
        if avg is not None and avg >= 9.0 and ratio >= 0.8:
            return "ODLICAN"
        if avg is not None and avg >= 8.5 and ratio >= 0.8:
            return "VRLO_DOBAR"
        return s["special"]

    def add_payments(s, y, fee, plan_type, enrolled_on):
        if fee <= 0:
            return
        if plan_type == "annual":
            parts = [("annual", fee, D(y, 10, 15))]
        else:
            a = round(fee * 0.2, 2)
            b = round(fee * 0.3, 2)
            parts = [("advance", a, enrolled_on), ("installment_1", a, D(y, 10, 1)),
                     ("installment_2", b, D(y + 1, 1, 1)), ("installment_3", round(fee - 2 * a - b, 2), D(y + 1, 4, 1))]
        debtor = rng.random() < 0.06
        for k, (inst, amount, due) in enumerate(parts):
            if inst == "advance":
                paid = enrolled_on
            else:
                paid = due + dt.timedelta(days=rng.randint(-14, 5))
                if rng.random() < 0.07:
                    paid = due + dt.timedelta(days=rng.randint(10, 45))
            if debtor and k == len(parts) - 1 and len(parts) > 1:
                continue
            if paid > TODAY:
                continue
            pay_rows.append([s["id"], ay_id[y], inst, amount, due, paid,
                             rng.choices(["bank_transfer", "card", "cash"], [70, 25, 5])[0]])

    def professor_for_thesis(s):
        fac = s["fac"]
        cands = [t for d, lst in profs.items() if dept_fac[d] == fac for t in lst]
        return cands

    def plan_thesis(s, start_from):
        """Plan thesis milestones starting from a date."""
        submitted_topic = start_from
        approved = submitted_topic + dt.timedelta(days=rng.randint(14, 35))
        submitted = approved + dt.timedelta(days=rng.randint(90, 200))
        defense = submitted + dt.timedelta(days=rng.randint(20, 45))
        cands = professor_for_thesis(s)
        mentor = rng.choice(cands)
        others = rng.sample([t for t in cands if t["id"] != mentor["id"]], 2)
        words = M.THESIS_WORDS
        title = rng.choice(M.THESIS_TEMPLATES[s["fac"]])
        for key in words:
            title = title.replace("{" + key + "}", rng.choice(words[key]))
        s["thesis"] = dict(topic=submitted_topic, approved=approved, submitted=submitted, defense=defense,
                           mentor=mentor["id"], chair=others[0]["id"], member=others[1]["id"], title=title,
                           grade=rng.choices([6, 7, 8, 9, 10], [5, 10, 25, 35, 25])[0] if s["skill"] > 0.6
                           else rng.choices([6, 7, 8, 9, 10], [15, 25, 30, 20, 10])[0])

    def thesis_defended_by(s, limit):
        t = s["thesis"]
        if not t:
            return False
        if s["coursework_done"] is None:
            return False
        if t["defense"] < s["coursework_done"]:
            t["defense"] = s["coursework_done"] + dt.timedelta(days=rng.randint(15, 40))
        return t["defense"] <= limit and t["defense"] <= TODAY

    def add_internship(s, code, y, start, end, status):
        comp = rng.choice(M.COMPANIES_BY_FIELD[s["fac"]])
        if s["city"] == "Niš" and s["fac"] == 1 and rng.random() < 0.7:
            comp = rng.choice(["HyperCube", "IngSoftware", "Innovative Software Technologies", "Kirey",
                               "Miticon", "Peaksel", "Prime Software", "Canic Code Lab"])
        sup = rng.choice(professor_for_thesis(s))["id"]
        m_first = rng.choice(MALE_NAMES + FEMALE_NAMES)
        intern_rows.append((s["id"], course[code]["id"], company_id[comp], ay_id[y], sup,
                            f"{m_first} {rng.choice(LAST_NAMES)}", start, end, course[code]["ects"] * 30, status))

    # ------------------------------------------------------------ simulation
    for y in ACADEMIC_YEARS:
        for s in students:
            if s["cohort"] > y or s["status"] != "active":
                continue
            etype = s["next_type"]
            # module choice
            if not s["module"] and s["prog"] in modules_of and module_from[modules_of[s["prog"]][0]] <= s["yos"]:
                opts = modules_of[s["prog"]]
                s["module"] = opts[0] if rng.random() < 0.55 else opts[1]
            # yearly enrollment, scholarship, tuition
            enrolled_on = (rand_date(rng, D(y, 7, 1), D(y, 9, 30)) if etype == "first_time"
                           else rand_date(rng, D(y, 9, 10), D(y, 10, 5)))
            sch = choose_scholarship(s, y, etype)
            base_fee = 0 if etype == "thesis_extension" else tuition(s["prog"], s["city"], y)
            fee = round(base_fee * (100 - (sch_pct[sch] if sch else 0)) / 100, 2)
            if sch:
                schol_rows.append((s["id"], ay_id[y], sch_id[sch], rand_date(rng, D(y, 9, 15), D(y, 10, 1))))
            plan_type = "annual" if rng.random() < 0.35 else "installments"
            ye_rows.append((s["id"], ay_id[y], s["yos"], etype, s["mode"], s["loc"], plan_type, fee, enrolled_on))
            add_payments(s, y, fee, plan_type, enrolled_on)
            if etype == "first_time":
                request(s, "ADM_UPIS", enrolled_on)

            # courses of this year
            todo = []
            if etype in ("first_time", "next_year"):
                todo = [(c, sem, False) for c, sem in plan_courses(s, s["yos"]) if c not in s["passed"]]
            carried = [(c, sem, True) for c, sem in s["carry"] if c not in s["passed"]]
            seen = set()
            courses_now = []
            for c, sem, is_carry in carried + todo:
                if c in seen:
                    continue
                seen.add(c)
                courses_now.append((c, sem, is_carry))
            s["carry"] = []
            year_grades, planned_ects, earned_ects = [], 0, 0
            pending_nov = []
            for code, sem, is_carry in courses_now:
                lid = s["loc"]
                oid = get_offering(code, y, sem, lid)
                eid_counter[0] += 1
                eid = eid_counter[0]
                e_on = enrolled_on if sem == "fall" else max(enrolled_on, D(y + 1, 2, 10))
                enroll_rows.append((eid, s["id"], oid, e_on, is_carry))
                enroll_of_offering[oid].append((eid, s))
                if is_carry:
                    request(s, "PRENET", e_on)
                kind = course[code]["kind"]
                if kind != "regular":
                    s.setdefault("special_courses", []).append((code, sem, y))
                    continue
                regular_enrollments.append((eid, s, oid, y, sem))
                planned_ects += course[code]["ects"]
                res = simulate_regular(s, eid, oid, code, y, sem)
                if res["result"] == "passed":
                    s["passed"].add(code)
                    year_grades.append(res["grade"])
                    earned_ects += course[code]["ects"]
                    s["last_pass"] = max(s.get("last_pass") or res["date"], res["date"])
                elif res["result"] == "registered_nov":
                    pending_nov.append((code, sem))
                elif res["result"] == "failed":
                    s["carry"].append((code, sem))
                else:                                  # in progress (current year)
                    s["carry"].append((code, sem))

            if y == CURRENT_YEAR:
                continue

            # ---- end of academic year y ----
            s["last_avg"] = sum(year_grades) / len(year_grades) if year_grades else None
            s["last_ratio"] = earned_ects / planned_ects if planned_ects else 1
            s["pending_nov"] = pending_nov
            outstanding = [c for c, _ in s["carry"]] + [c for c, _ in pending_nov]
            if not outstanding and s["coursework_done"] is None:
                s["coursework_done"] = s.get("last_pass") or D(y + 1, 6, 30)

            if s["level"] == "master":
                if etype == "first_time":
                    # internship in the spring semester
                    for code, sem, yy in s.get("special_courses", []):
                        if course[code]["kind"] == "internship":
                            start = rand_date(rng, D(y + 1, 3, 2), D(y + 1, 4, 15))
                            end = start + dt.timedelta(days=rng.randint(42, 63))
                            add_internship(s, code, y, start, end, "completed" if end < TODAY else "in_progress")
                            s["internship_done"] = end < TODAY
                    # thesis
                    if rng.random() < 0.75:
                        start = rand_date(rng, D(y + 1, 3, 1), D(y + 1, 6, 30))
                    else:
                        start = rand_date(rng, D(y + 1, 9, 1), D(y + 2, 2, 28))
                    plan_thesis(s, start)
                if thesis_defended_by(s, D(y + 1, 9, 30)):
                    s["status"], s["grad_date"] = "graduated", s["thesis"]["defense"]
                    continue
                s["next_type"] = "thesis_extension"
                if rng.random() < 0.04:
                    s["status"] = "dropped_out"
                    request(s, "ISPISIVANJE", rand_date(rng, D(y + 1, 9, 1), D(y + 1, 10, 15)))
                continue

            # bachelor
            if rng.random() < 0.07 * (1.25 - s["skill"]):
                s["status"] = "dropped_out"
                request(s, "ISPISIVANJE", rand_date(rng, D(y + 1, 9, 1), D(y + 1, 10, 15)))
                continue
            if s["yos"] < 4 and s["last_ratio"] >= 0.5:
                s["yos"] += 1
                s["next_type"] = "next_year"
            else:
                s["next_type"] = "repeat_year"
            # courses registered for the November 2026 period stay with the old enrollment,
            # they are not carried over into 2026/27

    # ---- state at "today" for theses and internships
    for s in students:
        if s["status"] == "dropped_out":
            continue
        if s["level"] == "master" and s["thesis"]:
            if s["status"] == "active":
                outstanding = ([c for c, _ in s["carry"] if course[c]["kind"] == "regular"]
                               + [c for c, _ in s.get("pending_nov", [])])
                if not outstanding and s["coursework_done"] is None:
                    s["coursework_done"] = s.get("last_pass") or TODAY
                if thesis_defended_by(s, TODAY):
                    s["status"], s["grad_date"] = "graduated", s["thesis"]["defense"]
        if (s["level"] == "bachelor" and s["status"] == "active" and s["yos"] == 4
                and s["cohort"] == 2023):
            r = rng.random()
            if r < 0.16:
                plan_thesis(s, rand_date(rng, D(2026, 9, 15), TODAY - dt.timedelta(days=1)))
            code = next((c for c, _, yy in s.get("special_courses", [])
                         if course[c]["kind"] == "internship" and yy == CURRENT_YEAR), None)
            if code:
                r = rng.random()
                if r < 0.1:
                    start = rand_date(rng, D(2026, 10, 1), D(2026, 10, 20))
                    add_internship(s, code, CURRENT_YEAR, start, start + dt.timedelta(days=rng.randint(60, 100)),
                                   "in_progress")
                elif r < 0.5:
                    start = rand_date(rng, D(2027, 2, 15), D(2027, 3, 31))
                    add_internship(s, code, CURRENT_YEAR, start, start + dt.timedelta(days=rng.randint(60, 90)),
                                   "planned")

    for s in students:
        t = s["thesis"]
        if not t or t["topic"] > TODAY or s["status"] == "dropped_out":
            continue
        course_code = M.THESIS_DEFENSE_COURSE[s["prog"]]
        if s["status"] == "graduated":
            status = "defended"
        elif t["submitted"] <= TODAY:
            status = "submitted"
        elif t["approved"] <= TODAY:
            status = "topic_approved"
        else:
            status = "topic_submitted"
        tid_ = len(thesis_rows) + 1
        thesis_rows.append((tid_, s["id"], course[course_code]["id"], t["title"], t["mentor"], status, t["topic"],
                            t["approved"] if status != "topic_submitted" else None,
                            t["submitted"] if status in ("submitted", "defended") else None,
                            t["defense"] if status == "defended" else None,
                            t["grade"] if status == "defended" else None))
        if status != "topic_submitted":
            committee_rows += [(tid_, t["mentor"], "mentor"), (tid_, t["chair"], "chair"),
                               (tid_, t["member"], "member")]
        if status in ("submitted", "defended"):
            request(s, "ODBRANA_MAS" if s["level"] == "master" else "ODBRANA_OAS", t["submitted"])
        if status == "defended":
            request(s, "UVERENJE_MAS", t["defense"] + dt.timedelta(days=rng.randint(3, 20)))
            if rng.random() < 0.6:
                request(s, "DIPLOMA_MAS", t["defense"] + dt.timedelta(days=rng.randint(20, 60)))
            if rng.random() < 0.15:
                request(s, "UVERENJE_MAS_EN", t["defense"] + dt.timedelta(days=rng.randint(10, 40)))

    # ------------------------------------------------------------ schedule of every offering
    for oid, info in offering_info.items():
        if course[info["code"]]["kind"] != "regular":
            continue
        y = info["y"]
        seq = ["January", "June", "September", "October"] if info["sem"] == "fall" else ["June", "September", "October"]
        for pname in seq:
            for term in (("A", "B") if pname in TWO_TERMS else ("A",)):
                get_exam(oid, y, pname, term)
    exam_rows.sort()

    # ------------------------------------------------------------ misc. student requests
    for s in students:
        for y in ACADEMIC_YEARS:
            if y < s["cohort"]:
                continue
            if s["status"] == "graduated" and s["grad_date"] and D(y, 10, 1) > s["grad_date"]:
                continue
            for code, p, lo, hi in (("POT_STATUS", 0.30, D(y, 10, 1), D(y + 1, 6, 30)),
                                    ("POT_STATUS_EN", 0.03, D(y, 10, 1), D(y + 1, 6, 30)),
                                    ("POT_ISPITI", 0.06, D(y + 1, 2, 1), D(y + 1, 9, 30)),
                                    ("NAST_PLAN", 0.03, D(y, 10, 1), D(y + 1, 9, 30)),
                                    ("PROMENA_TERMINA", 0.04, D(y + 1, 1, 10), D(y + 1, 1, 28)),
                                    ("IZBORNI", 0.02, D(y, 10, 1), D(y, 10, 20))):
                if rng.random() < p:
                    on = rand_date(rng, lo, hi)
                    if on > TODAY:
                        continue
                    status = ("submitted" if (TODAY - on).days < 3 else "in_progress"
                              if (TODAY - on).days < 7 else "rejected" if rng.random() < 0.02 else "completed")
                    request(s, code, on, status)

    # ------------------------------------------------------------ timetable, attendance, consultations
    session_rows, attendance_rows = [], []
    used = set()
    lab_prefix = ("CS", "IT", "SE", "IS")
    session_id = 0
    current_fall = [oid for oid, i in offering_info.items()
                    if i["y"] == CURRENT_YEAR and i["sem"] == "fall" and course[i["code"]]["kind"] == "regular"]
    sessions_of = defaultdict(list)
    teacher_busy = set()
    for oid in sorted(current_fall):
        info = offering_info[oid]
        n = len(enroll_of_offering[oid])
        lec, ast = lecturer_of[(info["code"], info["lid"])], assistant_of[(info["code"], info["lid"])]
        for stype, teacher in (("lecture", lec), ("exercise", ast)):
            if stype == "lecture":
                types = ("amphitheater", "classroom") if n > 36 else ("classroom", "amphitheater")
            elif info["code"].startswith(lab_prefix):
                types = ("computer_lab",)
            elif info["code"].startswith("AD"):
                types = ("design_studio",)
            else:
                types = ("classroom",)
            cands = sorted(rooms_by_loc[info["lid"]],
                           key=lambda r: (r["type"] not in types, r["cap"] < min(n, 36), rng.random()))
            placed = False
            for _ in range(200):
                wd = rng.randint(1, 5)
                start, end = rng.choice(SLOTS)
                if (teacher, wd, start) in teacher_busy:
                    continue
                for r in cands:
                    if (r["id"], wd, start) not in used:
                        used.add((r["id"], wd, start))
                        teacher_busy.add((teacher, wd, start))
                        session_id += 1
                        session_rows.append((session_id, oid, stype, teacher, wd, start, end, r["id"]))
                        sessions_of[oid].append((session_id, wd))
                        placed = True
                        break
                if placed:
                    break
            assert placed, f"could not schedule offering {oid}"
    week1 = SEMESTER_START[CURRENT_YEAR]
    for oid in current_fall:
        for eid, s in enroll_of_offering[oid]:
            if s["mode"] != "traditional":
                continue
            diligence = clip(0.55 + 0.45 * s["skill"] + rng.gauss(0, 0.08), 0.3, 0.99)
            for sess, wd in sessions_of[oid]:
                for week in range(1, 16):
                    day = week1 + dt.timedelta(days=7 * (week - 1) + wd - 1)
                    if day >= TODAY:
                        break
                    r = rng.random()
                    status = "present" if r < diligence else "excused" if r < diligence + 0.03 else "absent"
                    attendance_rows.append((sess, eid, week, day, status))

    slot_rows, booking_rows = [], []
    teaching_now = sorted({lecturer_of[(offering_info[o]["code"], offering_info[o]["lid"])] for o in current_fall}
                          | {assistant_of[(offering_info[o]["code"], offering_info[o]["lid"])] for o in current_fall})
    students_of_teacher = defaultdict(set)
    for oid in current_fall:
        info = offering_info[oid]
        for t in (lecturer_of[(info["code"], info["lid"])], assistant_of[(info["code"], info["lid"])]):
            for eid, s in enroll_of_offering[oid]:
                students_of_teacher[t].add(s["id"])
    student_by_id = {s["id"]: s for s in students}
    for t in teaching_now:
        teacher = teacher_by_id[t]
        wd = rng.randint(1, 5)
        start = rng.choice(["10:00", "12:00", "14:00", "16:00"])
        end = f"{int(start[:2]) + 2:02d}:00"
        online = rng.random() < 0.3
        room = None if online else rng.choice([r["id"] for r in rooms_by_loc[teacher["loc"]] if r["type"] == "classroom"])
        slot = len(slot_rows) + 1
        slot_rows.append((slot, t, ay_id[CURRENT_YEAR], "fall", wd, start, end, "online" if online else "in_person", room))
        for sid_ in sorted(students_of_teacher[t]):
            if rng.random() < 0.07:
                week = rng.randint(1, 6)
                day = week1 + dt.timedelta(days=7 * (week - 1) + wd - 1)
                status = "booked" if day >= TODAY else ("cancelled" if rng.random() < 0.12 else "held")
                booking_rows.append((len(booking_rows) + 1, slot, sid_, day, rng.choice(CONSULTATION_TOPICS), status))

    # ------------------------------------------------------------ surveys
    survey_rows, answer_rows, participation_rows = [], [], []
    survey_id = {}
    for y in ACADEMIC_YEARS:
        for sem, (o1, o2) in (("fall", (D(y + 1, 1, 5), D(y + 1, 1, 25))),
                              ("spring", (D(y + 1, 6, 1), D(y + 1, 6, 21)))):
            survey_id[(y, sem)] = len(survey_rows) + 1
            survey_rows.append((survey_id[(y, sem)], ay_id[y], sem, o1, o2))
    quality = {oid: clip(rng.gauss(4.05, 0.35), 2.6, 4.9) for oid in offering_info}
    for eid, s, oid, y, sem in regular_enrollments:
        if y not in (2024, 2025) or rng.random() > 0.5:
            continue
        sv = survey_id[(y, sem)]
        lo, hi = survey_rows[sv - 1][3], survey_rows[sv - 1][4]
        participation_rows.append((sv, s["id"], oid, rand_date(rng, lo, hi)))
        info = offering_info[oid]
        lec = teacher_by_id[lecturer_of[(info["code"], info["lid"])]]
        ast = teacher_by_id[assistant_of[(info["code"], info["lid"])]]
        mood = rng.gauss(0, 0.45)
        for qno, _, target in M.SURVEY_QUESTIONS:
            eff = lec["effect"] if target == "lecturer" else ast["effect"] if target == "assistant" else 0
            score = round(clip(quality[oid] + eff + mood + rng.gauss(0, 0.5), 1, 5))
            answer_rows.append((sv, oid, qno, score))
    rng.shuffle(answer_rows)          # no ordering that could link answers to a student

    # ------------------------------------------------------------ announcements
    ann_rows = []

    def ann(offering, faculty, teacher, staff_id, title, body, when):
        hour = rng.randint(8, 18)
        ann_rows.append((offering, faculty, teacher, staff_id, title, body,
                         f"{when.isoformat()} {hour:02d}:{rng.randint(0, 59):02d}:00{tz(when)}"))

    for y in ACADEMIC_YEARS:
        if D(y, 9, 20) <= TODAY:
            ann(None, None, None, rng.choice(staff_by[("student_services", 1)]),
                f"Početak nastave u školskoj {y}/{y + 1}. godini",
                f"Nastava u jesenjem semestru počinje {SEMESTER_START[y].strftime('%d.%m.%Y.')} u Beogradu i Nišu. "
                "Raspored časova je dostupan na LAMS-u.", D(y, 9, 22))
        if D(y, 9, 25) <= TODAY:
            ann(None, None, None, rng.choice(staff_by[("finance", 1)]), "Rokovi za uplatu školarine",
                "Studenti koji plaćaju u ratama uplaćuju 20% do 1. oktobra, 30% do 1. januara i 30% do 1. aprila.",
                D(y, 9, 25))
        for pname in ("January", "June", "September", "October"):
            start, _ = period_window(y, pname)
            pub = start - dt.timedelta(days=21)
            if pub <= TODAY:
                ann(None, None, None, rng.choice(staff_by[("student_services", 1)]),
                    f"Prijava ispita za {dict(January='januarski', June='junski', September='septembarski', October='oktobarski')[pname]} ispitni rok",
                    "Prijava ispita traje do sedam dana pre početka roka. Naknadna prijava ispita se plaća prema cenovniku.",
                    pub)
        nov_pub = D(y, 10, 15)
        if nov_pub <= TODAY:
            ann(None, None, None, rng.choice(staff_by[("student_services", 1)]),
                "Novembarski ispitni rok",
                "U novembarskom roku polažu se ispiti iz prethodnih godina, uz posebnu naknadu.", nov_pub)
        for fac, dean in deans.items():
            if D(y, 10, 3) <= TODAY:
                ann(None, fac, dean, None, "Poruka dekana na početku školske godine",
                    "Želim vam uspešnu školsku godinu. Konsultacije sa nastavnicima zakazujte preko sistema za zakazivanje.",
                    D(y, 10, 3))
            if D(y + 1, 2, 20) <= TODAY:
                ann(None, fac, dean, None, "Rezultati studentske ankete za jesenji semestar",
                    "Rezultati ankete po predmetima su dostupni nastavnicima. Hvala svima koji su učestvovali.",
                    D(y + 1, 2, 20))
    for oid in current_fall:
        info = offering_info[oid]
        lec = lecturer_of[(info["code"], info["lid"])]
        cname = course[info["code"]]["name"]
        ann(oid, None, lec, None, f"Dobrodošli na predmet {cname}",
            "Materijali za prvu nedelju su na LAMS-u. Predispitne obaveze i način bodovanja su opisani u planu predmeta.",
            SEMESTER_START[CURRENT_YEAR] - dt.timedelta(days=rng.randint(1, 4)))
        if rng.random() < 0.45:
            ann(oid, None, lec, None, "Objavljen je zadatak", "Rok za predaju je naveden na LAMS-u.",
                rand_date(rng, D(2026, 10, 9), TODAY - dt.timedelta(days=1)))
        if rng.random() < 0.15:
            ann(oid, None, assistant_of[(info["code"], info["lid"])], None, "Promena termina vežbi",
                "Vežbe ove nedelje se izuzetno održavaju u drugom terminu.",
                rand_date(rng, D(2026, 10, 9), TODAY - dt.timedelta(days=1)))
    for oid, info in offering_info.items():
        if info["y"] == 2025 and course[info["code"]]["kind"] == "regular" and rng.random() < 0.3:
            ann(oid, None, lecturer_of[(info["code"], info["lid"])], None, "Rezultati ispita",
                "Rezultati ispita i uvid u radove su objavljeni na LAMS-u.",
                D(2026, 2, 16) if info["sem"] == "fall" else D(2026, 7, 6))

    # ------------------------------------------------------------ output
    student_rows = []
    for s in students:
        student_rows.append((s["id"], s["index"], s["first"], s["last"], s["jmbg"], s["birth"],
                             "M" if s["male"] else "F", s["email"], s["phone"], s["address"], s["home"],
                             prog_id[s["prog"]], module_id.get(s["module"]), s["cohort"], s["yos"], s["mode"],
                             s["loc"], s["status"], s["grad_date"]))
    out.copy("student", ["student_id", "index_number", "first_name", "last_name", "personal_id", "date_of_birth",
                         "gender", "email", "phone", "address", "city", "program_id", "module_id",
                         "enrollment_year", "year_of_study", "study_mode", "location_id", "status",
                         "graduation_date"], student_rows)
    out.copy("year_enrollment", ["student_id", "academic_year_id", "year_of_study", "enrollment_type",
                                 "study_mode", "location_id", "payment_plan", "annual_fee_eur", "enrolled_on"], ye_rows)
    out.copy("student_scholarship", ["student_id", "academic_year_id", "scholarship_type_id", "awarded_on"], schol_rows)
    out.copy("tuition_payment", ["student_id", "academic_year_id", "installment", "amount_eur", "due_date",
                                 "paid_on", "method"], pay_rows)
    out.copy("course_offering", ["offering_id", "course_id", "academic_year_id", "semester", "location_id"], offerings)
    assignments = []
    for oid, info in offering_info.items():
        lec, ast = lecturer_of[(info["code"], info["lid"])], assistant_of[(info["code"], info["lid"])]
        assignments.append((oid, lec, "lecturer"))
        if ast != lec and course[info["code"]]["kind"] == "regular":
            assignments.append((oid, ast, "assistant"))
    out.copy("teaching_assignment", ["offering_id", "teacher_id", "assignment_role"], sorted(assignments))
    out.copy("class_session", ["session_id", "offering_id", "session_type", "teacher_id", "weekday",
                               "start_time", "end_time", "room_id"], session_rows)
    out.copy("enrollment", ["enrollment_id", "student_id", "offering_id", "enrolled_on", "is_carried_over"], enroll_rows)
    out.copy("attendance", ["session_id", "enrollment_id", "week_no", "class_date", "status"], attendance_rows)
    out.copy("assessment_component", ["component_id", "offering_id", "name", "component_type", "max_points"], comp_rows)
    out.copy("component_score", ["component_id", "enrollment_id", "points", "graded_on"], score_rows)
    out.copy("exam_period", ["exam_period_id", "academic_year_id", "name", "is_regular", "start_date", "end_date"],
             [(period_id[(y, n)], ay_id[y], n, n not in ("November", "December"),
               period_window(y, n, "A")[0], period_window(y, n, "B" if n in TWO_TERMS else "A")[1])
              for y in ACADEMIC_YEARS for n in PERIODS])
    out.copy("exam", ["exam_id", "offering_id", "exam_period_id", "term", "exam_date", "start_time", "room_id"],
             exam_rows)
    out.copy("exam_registration", ["registration_id", "exam_id", "enrollment_id", "registered_on",
                                   "late_registration", "status", "exam_points"], reg_rows)
    out.copy("exam_recognition", ["student_id", "course_id", "source_institution", "source_course_name", "grade",
                                  "decision_date"], recognitions)
    out.copy("internship", ["student_id", "course_id", "company_id", "academic_year_id", "supervisor_teacher_id",
                            "company_mentor", "start_date", "end_date", "hours", "status"], intern_rows)
    out.copy("thesis", ["thesis_id", "student_id", "course_id", "title", "mentor_teacher_id", "status",
                        "topic_submitted_on", "topic_approved_on", "submitted_on", "defense_date", "grade"],
             thesis_rows)
    out.copy("thesis_committee", ["thesis_id", "teacher_id", "committee_role"], committee_rows)
    out.copy("survey", ["survey_id", "academic_year_id", "semester", "opens_on", "closes_on"], survey_rows)
    out.copy("survey_answer", ["survey_id", "offering_id", "question_id", "score"], answer_rows)
    out.copy("survey_participation", ["survey_id", "student_id", "offering_id", "submitted_on"], participation_rows)
    out.copy("consultation_slot", ["slot_id", "teacher_id", "academic_year_id", "semester", "weekday",
                                   "start_time", "end_time", "mode", "room_id"], slot_rows)
    out.copy("consultation_booking", ["booking_id", "slot_id", "student_id", "consultation_date", "topic", "status"],
             booking_rows)
    out.copy("announcement", ["offering_id", "faculty_id", "author_teacher_id", "author_staff_id", "title", "body",
                              "published_at"], ann_rows)
    req_rows.sort(key=lambda r: (r[2], r[0]))
    out.copy("service_request", ["student_id", "fee_item_id", "requested_on", "status", "processed_by",
                                 "completed_on"], req_rows)

    out.sql("""DO $$
DECLARE r record;
BEGIN
    FOR r IN SELECT table_name, column_name FROM information_schema.columns
             WHERE table_schema = 'uni' AND is_identity = 'YES' LOOP
        EXECUTE format('SELECT setval(pg_get_serial_sequence(%L, %L), coalesce((SELECT max(%I) FROM uni.%I), 0) + 1, false)',
                       'uni.' || r.table_name, r.column_name, r.column_name, r.table_name);
    END LOOP;
END $$;

ANALYZE;""")
    for table, n in out.counts.items():
        print(f"  {table:24s} {n:>8,}")
    return out.text()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "db" / "init" / "05_seed.sql"))
    args = ap.parse_args()
    text = generate(args.seed)
    Path(args.out).write_text(text, encoding="utf-8")
    print(f"written {args.out} ({len(text.encode()) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
