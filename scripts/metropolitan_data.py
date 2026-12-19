"""
Reference data about Univerzitet Metropolitan used by generate_seed.py.

REAL (from metropolitan.ac.rs and official documents, as published in 2024-2026):
  * campuses and addresses, faculties, study programs, modules, degree titles
  * curricula: course codes, names, year/semester placement, elective blocks
    (bachelor IT, SE, RVI, IOM, DBM, GD, DIM; master INSS, ITS, MDB, VK)
  * ECTS and weekly hours of the Graphic Design program and of all master programs
  * tuition for 2025/2026 per program and campus, payment plan
  * price list of administrative services (Prilog 3, Odluka o školarini 2025/2026)
  * partner companies (internship hosts), survey questions marked "real"
ILLUSTRATIVE (plausible, invented where no public source was found):
  * departments (katedre), ECTS/hours of bachelor courses outside GD,
    prerequisites, rooms, scholarship types, tuition for years other than
    2025/2026, survey questions marked "illustrative"
All people (students, teachers, staff) and all their records are synthetic.
"""

LOCATIONS = [
    # id, city, address, postal code, phone
    (1, "Beograd", "Tadeuša Košćuška 63", "11158", "+381 11 203 08 85"),
    (2, "Niš", "Bulevar Svetog Cara Konstantina 80A", "18116", "+381 18 551 000"),
]

FACULTIES = [
    (1, "FIT", "Fakultet informacionih tehnologija", "Faculty of Information Technology"),
    (2, "FM", "Fakultet za menadžment", "Faculty of Management"),
    (3, "FDU", "Fakultet digitalnih umetnosti", "Faculty of Digital Arts"),
]

# illustrative
DEPARTMENTS = [
    # id, faculty, code, name
    (1, 1, "KSI", "Katedra za softversko inženjerstvo"),
    (2, 1, "KIT", "Katedra za informacione tehnologije i sisteme"),
    (3, 1, "KRN", "Katedra za računarske nauke i veštačku inteligenciju"),
    (4, 1, "KRI", "Katedra za računarske igre"),
    (5, 1, "KOP", "Katedra za opšte predmete i strane jezike"),
    (6, 2, "KMN", "Katedra za menadžment"),
    (7, 2, "KMK", "Katedra za marketing"),
    (8, 2, "KOM", "Katedra za operacioni menadžment"),
    (9, 3, "KGD", "Katedra za grafički dizajn"),
    (10, 3, "KIM", "Katedra za interaktivne medije i animaciju"),
]

PROGRAMS = [
    # id, faculty, code, name, name_en, level, ects, years, degree title
    (1, 1, "IT", "Informacione tehnologije", "Information Technology", "bachelor", 242, 4,
     "Diplomirani inženjer informacionih tehnologija i sistema"),
    (2, 1, "SE", "Softversko inženjerstvo", "Software Engineering", "bachelor", 242, 4,
     "Diplomirani inženjer softvera"),
    (3, 1, "RVI", "Razvoj video igara", "Video Game Development", "bachelor", 244, 4,
     "Diplomirani inženjer informacionih tehnologija"),
    (4, 2, "IOM", "Inženjerski i operacioni menadžment", "Engineering and Operations Management",
     "bachelor", 240, 4, "Diplomirani inženjer operacionog menadžmenta"),
    (5, 2, "DBM", "Digitalni biznis i marketing", "Digital Business and Marketing", "bachelor", 240, 4,
     "Diplomirani marketing menadžer"),
    (6, 3, "GD", "Grafički dizajn", "Graphic Design", "bachelor", 240, 4, "Diplomirani dizajner"),
    (7, 3, "DIM", "Dizajn interaktivnih medija", "Interactive Media Design", "bachelor", 240, 4,
     "Diplomirani dizajner"),
    (8, 1, "INSS", "Inteligentni i napredni softverski sistemi", "Intelligent and Advanced Software Systems",
     "master", 60, 1, "Master inženjer softvera"),
    (9, 1, "ITS", "Informacione tehnologije i sistemi", "Information Technology and Systems", "master", 60, 1,
     "Master inženjer informacionih tehnologija"),
    (10, 2, "MDB", "Digitalni biznis", "Digital Business", "master", 60, 1, "Master menadžer"),
    (11, 3, "VK", "Vizuelne komunikacije", "Visual Communications", "master", 60, 1, "Master dizajner"),
]

MODULES = [
    # id, program code, code, name, name_en, from year
    (1, "ITS", "ITS-IS", "Informacioni sistemi organizacija", "Information Systems of Organizations", 1),
    (2, "ITS", "ITS-SB", "Sajber bezbednost", "Cybersecurity", 1),
    (3, "DIM", "DIM-IMA", "Interaktivni mediji i animacija", "Interactive Media and Animation", 3),
    (4, "DIM", "DIM-DVI", "Dizajn video igara", "Video Game Design", 3),
]

# Tuition 2025/2026 in EUR (Odluka o školarini 2025/2026). None = not offered in Niš.
TUITION_2025 = {
    "IT": (2990, 2490), "SE": (2990, 2490), "RVI": (2990, 2490), "IOM": (2490, None),
    "DBM": (2490, 1990), "GD": (3990, 3390), "DIM": (3990, None),
    "INSS": (2990, None), "ITS": (2990, None), "MDB": (2490, None), "VK": (3990, None),
}
# other years: illustrative difference to 2025/2026
TUITION_YEAR_DELTA = {2023: -200, 2024: -100, 2025: 0, 2026: 0}

# ---------------------------------------------------------------------------
# Courses: code, name (sr), name (en), ects, lecture hours, exercise hours.
# None = derived by a default rule in the generator (illustrative).
# ---------------------------------------------------------------------------
COURSES = [
    # ---- FIT bachelor (IT, SE, RVI) ----
    ("IT101", "Osnove informacionih tehnologija", "Fundamentals of Information Technology", 8, None, None),
    ("CS100", "Uvod u programiranje (Python)", "Introduction to Programming (Python)", None, None, None),
    ("NT110", "Poslovna komunikacija", "Business Communication", None, None, None),
    ("MA104", "Matematika", "Mathematics", None, None, None),
    ("NT111", "Engleski 1", "English 1", 4, 3, 0),
    ("CS101", "Objektno-orijentisano programiranje 1", "Object-Oriented Programming 1", None, None, None),
    ("CS120", "Organizacija računara", "Computer Organization", None, None, None),
    ("CS105", "Osnove veb tehnologija", "Fundamentals of Web Technologies", None, None, None),
    ("IT131", "Računarske mreže", "Computer Networks", None, None, None),
    ("NT112", "Engleski 2", "English 2", 4, 3, 0),
    ("CS202", "Objektno-orijentisano programiranje 2", "Object-Oriented Programming 2", None, None, None),
    ("IT250", "Baze podataka", "Databases", None, None, None),
    ("CS215", "Diskretne strukture", "Discrete Structures", None, None, None),
    ("SE201", "Uvod u softversko inženjerstvo", "Introduction to Software Engineering", None, None, None),
    ("NT213", "Engleski za informatičare", "English for IT", 4, 3, 0),
    ("CS203", "Algoritmi i strukture podataka", "Algorithms and Data Structures", None, None, None),
    ("CS230", "Distribuirani sistemi", "Distributed Systems", None, None, None),
    ("CS130", "C/C++ programski jezik", "C/C++ Programming Language", None, None, None),
    ("MA273", "Osnove verovatnoće i statistike", "Fundamentals of Probability and Statistics", None, None, None),
    ("NT475", "Pravo na internetu", "Internet Law", None, None, None),
    ("IT354", "Veb sistemi 1", "Web Systems 1", None, None, None),
    ("CS320", "Operativni sistemi", "Operating Systems", None, None, None),
    ("IT380", "Inženjerstvo i integracija sistema", "Systems Engineering and Integration", None, None, None),
    ("CS360", "Veštačka inteligencija", "Artificial Intelligence", None, None, None),
    ("CS322", "C# programski jezik", "C# Programming Language", None, None, None),
    ("CS330", "Razvoj mobilnih aplikacija", "Mobile Application Development", None, None, None),
    ("IT390", "Profesionalna praksa i etika", "Professional Practice and Ethics", None, None, None),
    ("IT355", "Veb sistemi 2", "Web Systems 2", None, None, None),
    ("IT382", "Zaštita računarskih sistema", "Computer Systems Protection", None, None, None),
    ("IT335", "Administracija računarskih sistema i mreža", "Administration of Computer Systems and Networks", None, None, None),
    ("CS310", "Skripting jezici u veb razvoju", "Scripting Languages in Web Development", None, None, None),
    ("CS375", "Mašinsko učenje", "Machine Learning", None, None, None),
    ("SE350", "Razvoj softvera u realnom vremenu", "Real-Time Software Development", None, None, None),
    ("IT375", "Kriptografija i kripto tehnologija", "Cryptography and Crypto Technology", None, None, None),
    ("SE425", "Upravljanje projektima razvoja softvera", "Software Development Project Management", None, None, None),
    ("IS460", "Robotska automatizacija procesa", "Robotic Process Automation", None, None, None),
    ("CS420", "Primene veštačke inteligencije", "Applications of Artificial Intelligence", None, None, None),
    ("IT465", "Bezbednost softvera i veb sistema", "Security of Software and Web Systems", None, None, None),
    ("IT470", "Etičko hakovanje i penetraciono testiranje", "Ethical Hacking and Penetration Testing", None, None, None),
    ("SE455", "Softverski sistemi sa IoT", "Software Systems with IoT", None, None, None),
    ("CS440", "Analitika podataka", "Data Analytics", None, None, None),
    ("IS450", "Analiza i projektovanje sistema", "System Analysis and Design", None, None, None),
    ("IT475", "Blokčejn tehnologija u zaštiti podataka", "Blockchain Technology in Data Protection", None, None, None),
    ("CS490", "Projekat primene veštačke inteligencije", "Artificial Intelligence Application Project", None, None, None),
    ("SE485", "Projekat razvoja softvera u realnom vremenu", "Real-Time Software Development Project", None, None, None),
    ("IT485", "Projekat zaštite računarskog sistema", "Computer System Protection Project", None, None, None),
    ("CS450", "Klaud računarstvo", "Cloud Computing", None, None, None),
    ("IT491", "Stručna praksa", "Professional Internship", None, None, None),
    ("IT495", "Završni rad", "Graduation Thesis", None, None, None),
    ("SE101", "Razvoj softvera i inženjeri softvera", "Software Development and Software Engineers", None, None, None),
    ("MA120", "Linearna algebra", "Linear Algebra", None, None, None),
    ("MA105", "Matematička analiza", "Mathematical Analysis", None, None, None),
    ("SE222", "Inženjerstvo zahteva", "Requirements Engineering", None, None, None),
    ("SE310", "Konstruisanje softvera", "Software Construction", None, None, None),
    ("SE311", "Projektovanje i arhitektura softvera", "Software Design and Architecture", None, None, None),
    ("IT230", "Interakcija čovek-računar", "Human-Computer Interaction", None, None, None),
    ("SE321", "Obezbeđenje kvaliteta, testiranje i evolucija softvera", "Software Quality Assurance, Testing and Evolution", None, None, None),
    ("SE330", "Agilne metode razvoja softvera", "Agile Software Development", None, None, None),
    ("SE491", "Stručna praksa", "Professional Internship", None, None, None),
    ("SE495", "Završni rad", "Graduation Thesis", None, None, None),
    ("CS106", "Uvod u programiranje video igara (C#)", "Introduction to Video Game Programming (C#)", None, None, None),
    ("AD174", "Uvod u video igre", "Introduction to Video Games", 6, None, None),
    ("AD185", "Izrada 3D video igara", "3D Video Game Development", 8, None, None),
    ("AD110", "Osnove grafičkog dizajna", "Fundamentals of Graphic Design", 8, 2, 4),
    ("AD220", "Dizajn video igara", "Video Game Design", 8, None, None),
    ("CS232", "Programiranje 2D igara", "2D Game Programming", None, None, None),
    ("CS233", "Programiranje 3D igara", "3D Game Programming", None, None, None),
    ("AD273", "Analiza video igara", "Video Game Analysis", None, None, None),
    ("AD330", "Dizajn interakcije i korisničkog iskustva", "Interaction and User Experience Design", 8, None, None),
    ("AD140", "Uvod u 3D modelovanje i animaciju", "Introduction to 3D Modelling and Animation", None, None, None),
    ("AD323", "Unreal okruženje za razvoj video igara", "Unreal Engine for Video Game Development", None, None, None),
    ("AD356", "3D modelovanje (Maya)", "3D Modelling (Maya)", 8, None, None),
    ("CS361", "Veštačka inteligencija u igrama", "Artificial Intelligence in Games", None, None, None),
    ("CS365", "Interakcija korisnika i testiranje igara", "Player Interaction and Game Testing", None, None, None),
    ("CS445", "Softverska okruženja za razvoj video igara", "Software Frameworks for Video Game Development", None, None, None),
    ("AD369", "Razvoj karaktera i okruženja za video igre", "Character and Environment Design for Video Games", 8, None, None),
    ("AD165", "Uvod u animaciju", "Introduction to Animation", 6, None, None),
    ("AD477", "Vizuelna naracija i dramaturgija video igara", "Visual Narrative and Dramaturgy of Video Games", None, None, None),
    ("AD425", "Virtuelna i proširena realnost u video igrama", "Virtual and Augmented Reality in Video Games", None, None, None),
    ("AD462", "Projekat izrade video igara", "Video Game Development Project", None, None, None),
    ("CS491", "Stručna praksa", "Professional Internship", None, None, None),
    ("CS495", "Završni rad", "Graduation Thesis", None, None, None),
    # ---- FM bachelor (IOM, DBM) ----
    ("MG100", "Računari u biznisu", "Computers in Business", None, None, None),
    ("MG110", "Principi menadžmenta", "Principles of Management", None, None, None),
    ("MA100", "Osnove poslovne matematike", "Fundamentals of Business Mathematics", None, None, None),
    ("MG120", "Poslovna komunikacija", "Business Communication", None, None, None),
    ("MG115", "Principi mikroekonomije", "Principles of Microeconomics", None, None, None),
    ("MG135", "Organizaciono ponašanje", "Organizational Behaviour", None, None, None),
    ("MG105", "Uvod u poslovnu statistiku", "Introduction to Business Statistics", None, None, None),
    ("MG130", "Digitalne tehnologije u biznisu", "Digital Technologies in Business", None, None, None),
    ("MG210", "Upravljačko računovodstvo", "Management Accounting", None, None, None),
    ("MG220", "Osnove poslovne analitike", "Fundamentals of Business Analytics", None, None, None),
    ("MK201", "Principi marketinga", "Principles of Marketing", None, None, None),
    ("OM225", "Uvod u operacioni menadžment", "Introduction to Operations Management", None, None, None),
    ("NT214", "Engleski jezik za menadžere", "English for Managers", 4, 3, 0),
    ("MG215", "Menadžment ljudskih resursa", "Human Resource Management", None, None, None),
    ("MG225", "Etika i društvena odgovornost", "Ethics and Social Responsibility", None, None, None),
    ("OM270", "Osnove upravljanja poslovnim procesima", "Fundamentals of Business Process Management", None, None, None),
    ("OM275", "Projektovanje, planiranje i rad lanca snabdevanja", "Supply Chain Design, Planning and Operation", None, None, None),
    ("OM285", "Upravljanje nabavkom i proizvodnjom", "Procurement and Production Management", None, None, None),
    ("MG315", "Upravljanje proizvodom", "Product Management", None, None, None),
    ("MG325", "Digitalni biznis", "Digital Business", None, None, None),
    ("MG335", "Strategije digitalnog biznisa", "Digital Business Strategies", None, None, None),
    ("OM326", "Upravljanje uslužnim operacijama", "Service Operations Management", None, None, None),
    ("OM346", "Upravljanje logistikom i distribucijom", "Logistics and Distribution Management", None, None, None),
    ("MG380", "Pravo u uslovima digitalnog biznisa", "Law in Digital Business", None, None, None),
    ("OM365", "Upravljanje projektima", "Project Management", None, None, None),
    ("OM347", "Upravljanje lancima snabdevanja primenom digitalnih tehnologija", "Digital Supply Chain Management", None, None, None),
    ("OM330", "Strategija operacija", "Operations Strategy", None, None, None),
    ("OM360", "Projektovanje digitalnog rada", "Digital Work Design", None, None, None),
    ("OM385", "Osnovni koncept industrije 4.0", "Fundamentals of Industry 4.0", None, None, None),
    ("MG321", "Upravljanje učinkom", "Performance Management", None, None, None),
    ("MG415", "Digitalna transformacija", "Digital Transformation", None, None, None),
    ("MG470", "Inovacije i preduzetništvo u digitalnom biznisu", "Innovation and Entrepreneurship in Digital Business", None, None, None),
    ("OM447", "Upravljanje globalnim lancima snabdevanja", "Global Supply Chain Management", None, None, None),
    ("OM448", "Održive operacije", "Sustainable Operations", None, None, None),
    ("OM445", "Upravljanje maloprodajnim lancem snabdevanja", "Retail Supply Chain Management", None, None, None),
    ("MG435", "Privlačenje i rad sa talentima", "Talent Acquisition and Management", None, None, None),
    ("OM435", "Upravljanje kvalitetom", "Quality Management", None, None, None),
    ("OM480", "Uvod u operaciona istraživanja", "Introduction to Operations Research", None, None, None),
    ("OM471", "Planiranje novog preduzetničkog poduhvata", "New Venture Planning", None, None, None),
    ("MG445", "Određivanje zarada i podsticaja", "Compensation and Incentives", None, None, None),
    ("MG440", "Radni odnosi i odnosi zaposlenih", "Labour and Employee Relations", None, None, None),
    ("MG475", "Međunarodno poslovanje", "International Business", None, None, None),
    ("MG450", "Analitika ljudskih resursa", "Human Resources Analytics", None, None, None),
    ("MG490", "Projekat primene digitalnog poslovanja", "Digital Business Application Project", None, None, None),
    ("MG491", "Stručna praksa", "Professional Internship", None, None, None),
    ("MG495", "Završni rad", "Graduation Thesis", None, None, None),
    ("MK260", "Marketing istraživanja", "Marketing Research", None, None, None),
    ("MG240", "Osnove finansijskog menadžmenta", "Fundamentals of Financial Management", None, None, None),
    ("MK220", "Ponašanje potrošača", "Consumer Behaviour", None, None, None),
    ("MK325", "Digitalni marketing", "Digital Marketing", None, None, None),
    ("MK320", "Analiza podataka marketinga", "Marketing Data Analysis", None, None, None),
    ("MK343", "Strategija digitalnog marketinga", "Digital Marketing Strategy", None, None, None),
    ("MK345", "Digitalno oglašavanje", "Digital Advertising", None, None, None),
    ("MK355", "Principi maloprodaje", "Principles of Retail", None, None, None),
    ("MG320", "Digitalna ekonomija", "Digital Economy", None, None, None),
    ("MG480", "Zelena i cirkularna ekonomija", "Green and Circular Economy", None, None, None),
    ("MK410", "Menadžment digitalnog marketinga", "Digital Marketing Management", None, None, None),
    ("MK441", "Brend menadžment", "Brand Management", None, None, None),
    ("MK486", "Digitalni B2B marketing", "Digital B2B Marketing", None, None, None),
    ("MK451", "Međunarodni marketing", "International Marketing", None, None, None),
    ("MK400", "Upravljanje maloprodajom", "Retail Management", None, None, None),
    ("MK442", "Strategija maloprodaje", "Retail Strategy", None, None, None),
    ("MK230", "Brend menadžment", "Brand Management", 8, None, None),
    ("OM323", "Upravljanje projektima", "Project Management", 8, None, None),
    # ---- FDU bachelor: Graphic Design (ECTS and hours as published) ----
    ("AD101", "Crtanje 1", "Drawing 1", 6, 2, 4),
    ("AD120", "Pismo", "Lettering", 6, 2, 2),
    ("AD108", "Istorija dizajna", "History of Design", 6, 3, 1),
    ("AD102", "Crtanje 2", "Drawing 2", 6, 2, 3),
    ("AD125", "Tipografija", "Typography", 6, 2, 2),
    ("AD162", "Forme grafičkog dizajna", "Forms of Graphic Design", 8, 2, 3),
    ("AD111", "Istorija umetnosti starog i srednjeg veka", "History of Ancient and Medieval Art", 6, 3, 1),
    ("AD204", "Crtanje i stilizacija oblika", "Drawing and Stylization of Forms", 6, 1, 3),
    ("AD325", "Korporativni identitet", "Corporate Identity", 6, 2, 2),
    ("AD211", "Grafički dizajn 1", "Graphic Design 1", 8, 2, 3),
    ("AD250", "Digitalna fotografija", "Digital Photography", 6, 2, 3),
    ("NT215", "Engleski za dizajnere", "English for Designers", 4, 3, 0),
    ("AD311", "Grafički dizajn 2", "Graphic Design 2", 6, 2, 3),
    ("AD240", "Vizuelni identitet", "Visual Identity", 6, 2, 3),
    ("AD206", "Likovna forma", "Visual Form", 6, 2, 3),
    ("AD115", "Vizuelna kultura", "Visual Culture", 6, 3, 0),
    ("AD112", "Istorija umetnosti novog veka", "History of Modern Age Art", 6, 3, 1),
    ("AD260", "Ilustracija", "Illustration", 8, 3, 2),
    ("AD321", "Dizajn publikacija 1", "Publication Design 1", 8, 3, 3),
    ("AD251", "Veb dizajn 1", "Web Design 1", 8, 2, 3),
    ("AD201", "Istorija moderne i savremene umetnosti", "History of Modern and Contemporary Art", 6, 3, 1),
    ("AD322", "Dizajn publikacija 2", "Publication Design 2", 8, 3, 2),
    ("AD310", "Dizajn pakovanja 1", "Packaging Design 1", 8, 2, 3),
    ("AD355", "3D modelovanje (3ds Max)", "3D Modelling (3ds Max)", 6, 3, 2),
    ("AD170", "Digitalne komunikacije", "Digital Communications", 8, 2, 3),
    ("AD312", "Dizajn pakovanja 2", "Packaging Design 2", 8, 2, 3),
    ("AD385", "Portfolio", "Portfolio", 2, 2, 2),
    ("AD372", "Kompoziting u grafičkom dizajnu", "Compositing in Graphic Design", 8, 3, 4),
    ("AD415", "Teorija vizuelne kulture", "Theory of Visual Culture", 8, 3, 0),
    ("AD261", "Interaktivni mediji 1", "Interactive Media 1", 6, 2, 3),
    ("AD340", "Digitalna ilustracija", "Digital Illustration", 8, 3, 3),
    ("AD411", "Grafički dizajn 3", "Graphic Design 3", 8, 3, 3),
    ("AD156", "Animirana grafika", "Motion Graphics", 8, 2, 3),
    ("AD352", "Veb dizajn 2", "Web Design 2", 8, 2, 3),
    ("AD491", "Stručna praksa za GD", "Professional Internship (Graphic Design)", 2, 0, 0),
    ("AD495", "Završni rad – grafički dizajn", "Graduation Thesis – Graphic Design", 2, 0, 0),
    # ---- FDU bachelor: Interactive Media Design ----
    ("AD103", "Crtanje i slikanje", "Drawing and Painting", 6, None, None),
    ("AD270", "Izrada računarske animacije", "Computer Animation", 8, None, None),
    ("AD350", "Dramaturgija", "Dramaturgy", 6, None, None),
    ("AD262", "Interaktivni mediji 2", "Interactive Media 2", 8, None, None),
    ("AD281", "Dramaturgija zvuka", "Sound Dramaturgy", 8, None, None),
    ("AD331", "Animacija 1", "Animation 1", 8, None, None),
    ("AD434", "Snimanje i dizajn zvuka", "Sound Recording and Design", 8, None, None),
    ("AD370", "Vizuelni efekti", "Visual Effects", 8, None, None),
    ("AD332", "Animacija 2", "Animation 2", 8, None, None),
    ("AD255", "Digitalni video", "Digital Video", 8, None, None),
    ("AD368", "Vizuelna naracija i dramaturgija video igara", "Visual Narrative and Dramaturgy of Video Games", 8, None, None),
    ("AD455", "Timski razvoj video igara", "Team Video Game Development", 8, None, None),
    ("AD373", "Analiza video igara", "Video Game Analysis", 6, None, None),
    ("AD492", "Stručna praksa za DIM", "Professional Internship (Interactive Media Design)", 2, 0, 0),
    ("AD496", "Završni rad – Dizajn interaktivnih medija", "Graduation Thesis – Interactive Media Design", 4, 0, 0),
    # ---- master: Inteligentni i napredni softverski sistemi (published ECTS) ----
    ("CS515", "Principi i tehnike veštačke inteligencije", "Principles and Techniques of Artificial Intelligence", 6, 3, 2),
    ("SE515", "Softverska arhitektura", "Software Architecture", 6, 3, 2),
    ("CS565", "Mašinsko učenje", "Machine Learning", 6, 3, 2),
    ("CS520", "Primenjeno duboko učenje", "Applied Deep Learning", 6, 3, 2),
    ("SE535", "Inteligentni agenti", "Intelligent Agents", 6, 3, 2),
    ("CS525", "Računarski vid", "Computer Vision", 6, 3, 2),
    ("SE560", "Tehnologije semantičkog veba", "Semantic Web Technologies", 6, 3, 2),
    ("CS541", "Inteligentni sistemi za e-učenje", "Intelligent e-Learning Systems", 6, 3, 2),
    ("SE520", "Primenjeni distribuirani sistemi", "Applied Distributed Systems", 6, 3, 2),
    ("SE525", "DevOps razvoj i evolucija softvera", "DevOps Software Development and Evolution", 6, 3, 2),
    ("SE540", "Razvoj IoT aplikacija", "Development of IoT Applications", 6, 3, 2),
    ("SE545", "Agilne metode razvoja softvera (master)", "Agile Methods of Software Development", 6, 3, 2),
    ("SE575", "Obezbeđenje kvaliteta softvera", "Software Quality Assurance", 6, 3, 2),
    ("SE570", "Inženjerstvo zahteva softvera i sistema", "Software and Systems Requirements Engineering", 6, 3, 2),
    ("SE580", "Skalabilni softverski sistemi", "Scalable Software Systems", 6, 3, 2),
    ("SE573", "Projektovanje aplikacionih programskih interfejsa (API)", "Designing Application Programming Interfaces (APIs)", 6, 3, 2),
    ("SE565", "Upravljanje projektima razvoja softvera (master)", "Software Development Project Management", 6, 3, 2),
    ("OM545", "Preduzetništvo i inovacije", "Entrepreneurship and Innovation", 6, 3, 2),
    ("SE585", "Projekat razvoja softvera", "Software Development Project", 6, 0, 4),
    ("SE590", "Stručna praksa", "Professional Practice", 3, 0, 0),
    ("SE595", "Završni rad master studija – istraživački rad", "Master Thesis – Research Work", 15, 0, 0),
    ("SE596", "Završni rad master studija – izrada i odbrana", "Master Thesis – Preparation and Defense", 6, 0, 0),
    # ---- master: Informacione tehnologije i sistemi ----
    ("IS515", "Metode analize i projektovanja informacionih sistema", "Analysis Methods and IS Design", 6, 3, 2),
    ("IS525", "Arhitekture organizacija", "Architectures of Organizations", 6, 3, 2),
    ("IS545", "Analitika za podršku odlučivanju", "Analytics for Decision Support", 6, 3, 2),
    ("IS556", "Strategija i upravljanje informacionim sistemima", "IS Strategy and Management", 6, 3, 2),
    ("IS570", "Revizija i kontrola informacionih sistema", "Audit and Control of Information Systems", 6, 3, 2),
    ("IS501", "IT infrastruktura", "IT Infrastructure", 6, 3, 2),
    ("IS566", "Upravljanje podacima i informacijama", "Data and Information Management", 6, 3, 2),
    ("CS531", "Bezbednost informacija i računarskih mreža", "Information and Computer Network Security", 6, 3, 2),
    ("CS532", "Napredna bezbednost operativnih sistema", "Advanced Operating System Security", 6, 3, 2),
    ("CS505", "Primenjena kriptografija", "Applied Cryptography", 6, 3, 2),
    ("CS533", "Napredna digitalna forenzika", "Advanced Cyber Forensics", 6, 3, 2),
    ("CS534", "Napredna prevencija hakovanja", "Advanced Hacking Prevention", 6, 3, 2),
    ("CS545", "Sajber bezbednost i blokčejn", "Cybersecurity and Blockchain", 6, 3, 2),
    ("CS538", "Ranjivosti i bezbednost softvera", "Software Vulnerabilities and Security", 6, 3, 2),
    ("IT585", "Projekat primene IT", "IT Application Project", 6, 0, 4),
    ("IT590", "Stručna praksa", "Professional Practice", 3, 0, 0),
    ("IT595", "Završni rad master studija – istraživački rad", "Master Thesis – Research Work", 15, 0, 0),
    ("IT596", "Završni rad master studija – izrada i odbrana", "Master Thesis – Development and Defense", 6, 0, 0),
    # ---- master: Digitalni biznis ----
    ("MG500", "Modeli digitalnog biznisa", "Digital Business Models", 6, 3, 2),
    ("MG510", "Upravljanje digitalnom transformacijom", "Managing Digital Transformation", 6, 3, 2),
    ("MG515", "Inteligentna automatizacija", "Intelligent Automation", 6, 3, 2),
    ("MG525", "Upravljanje inovacijama i tehnologijama", "Managing Innovations and Technologies", 6, 3, 2),
    ("MG530", "Poslovna analiza", "Business Analysis", 6, 3, 2),
    ("MK515", "Strategija i menadžment digitalnog marketinga", "Strategy and Management of Digital Marketing", 6, 3, 2),
    ("MK520", "Kreiranje digitalnog brenda", "Creating a Digital Brand", 6, 3, 2),
    ("MK525", "Kampanje digitalnog marketinga", "Digital Marketing Campaigns", 6, 3, 2),
    ("MG535", "Digitalno preduzetništvo", "Digital Entrepreneurship", 6, 3, 2),
    ("MG545", "Strateški menadžment i liderstvo", "Strategic Management and Leadership", 6, 3, 2),
    ("NT500", "Etika i privatnost podataka", "Ethics and Data Privacy", 6, 3, 2),
    ("MG580", "Metode istraživanja u digitalnom biznisu", "Research Methods for Digital Business", 6, 3, 2),
    ("MG591", "Stručna praksa", "Professional Practice", 3, 0, 0),
    ("MG594", "Istraživanje u završnom radu", "Research in the Final Thesis", 10, 0, 0),
    ("MG595", "Priprema i odbrana završnog rada", "Preparation and Defense of Final Thesis", 5, 0, 0),
    # ---- master: Vizuelne komunikacije ----
    ("AD505", "Istraživanje u dizajnu", "Design Research", 8, 3, 2),
    ("AD510", "Vizuelne komunikacije", "Visual Communications", 10, 3, 3),
    ("AD520", "Kreativne inovacije u preduzetništvu", "Creative Innovations in Entrepreneurship", 4, 2, 1),
    ("AD525", "Kreativnost na mobilnim platformama", "Creativity on Mobile Platforms", 4, 2, 1),
    ("AD530", "Dizajn jedinstvenog korisničkog iskustva", "Designing a Unique User Experience", 4, 2, 1),
    ("AD535", "Oglašavanje", "Advertising", 4, 2, 1),
    ("AD540", "Fotografija – autorska, reklamna i modna", "Photography – Copyright, Advertising and Fashion", 4, 2, 1),
    ("AD545", "Promocija dizajnerskih rešenja", "Promotion of Design Solutions", 4, 2, 1),
    ("AD550", "Prostorna vizualizacija", "Spatial Visualization", 4, 2, 1),
    ("AD565", "Digitalna kultura", "Digital Culture", 4, 2, 1),
    ("AD575", "Strateški dizajn", "Strategic Design", 4, 2, 1),
    ("AD580", "Dizajn studio", "Design Studio", 12, 2, 6),
    ("AD594", "Završni rad – studijski istraživački rad", "Final Thesis – Study Research Work", 12, 0, 0),
    ("AD595", "Završni rad", "Final Thesis", 6, 0, 0),
]

INTERNSHIP_CODES = {"IT491", "SE491", "CS491", "MG491", "AD491", "AD492", "SE590", "IT590", "MG591"}
THESIS_CODES = {"IT495", "SE495", "CS495", "MG495", "AD495", "AD496",
                "SE595", "SE596", "IT595", "IT596", "MG594", "MG595", "AD594", "AD595"}
# the course whose completion is the thesis defense, per program
THESIS_DEFENSE_COURSE = {"IT": "IT495", "SE": "SE495", "RVI": "CS495", "IOM": "MG495", "DBM": "MG495",
                         "GD": "AD495", "DIM": "AD496", "INSS": "SE596", "ITS": "IT596",
                         "MDB": "MG595", "VK": "AD595"}

# department of a course (illustrative mapping)
GAME_COURSES = {"CS106", "CS232", "CS233", "CS361", "CS365", "CS445", "AD174", "AD185", "AD220",
                "AD273", "AD323", "AD425", "AD462", "AD477", "AD368", "AD369", "AD373", "AD455"}
KIM_COURSES = {"AD103", "AD165", "AD270", "AD261", "AD262", "AD350", "AD156", "AD356", "AD281",
               "AD331", "AD332", "AD434", "AD370", "AD255", "AD140", "AD330", "AD352", "AD251",
               "AD492", "AD496", "AD525", "AD530", "AD550"}


def department_code(code):
    if code in GAME_COURSES:
        return "KRI"
    prefix = code[:2]
    if prefix == "AD":
        return "KIM" if code in KIM_COURSES else "KGD"
    return {"SE": "KSI", "IT": "KIT", "IS": "KIT", "CS": "KRN", "MA": "KOP", "NT": "KOP",
            "MG": "KMN", "MK": "KMK", "OM": "KOM"}[prefix]


# ---------------------------------------------------------------------------
# Curricula (as published). G(code, choose, *options) = elective block.
# ---------------------------------------------------------------------------
def G(code, choose, *options):
    return ("G", code, choose, options)


_FM_Y1 = {"fall": ["MG100", "MG110", "MA100", "MG120", "NT111"],
          "spring": ["MG115", "MG135", "MG105", "MG130", "NT112"]}

CURRICULA = {
    "IT": {None: {
        1: {"fall": ["IT101", "CS100", "NT110", "MA104", "NT111"],
            "spring": ["CS101", "CS120", "CS105", "IT131", "NT112"]},
        2: {"fall": ["CS202", "IT250", "CS215", "SE201", "NT213"],
            "spring": ["CS203", "CS230", "CS130", "MA273", "NT475"]},
        3: {"fall": ["IT354", "CS320", "IT380", "CS360", G("A1", 1, "CS322", "CS330", "IT390")],
            "spring": ["IT355", "IT382", "IT335", "CS310", G("C1", 1, "CS375", "SE350", "IT375")]},
        4: {"fall": ["SE425", "MG470", G("C2", 2, "IS460", "CS420", "IT465", "IT470", "SE455")],
            "spring": ["CS450", G("C4", 1, "CS440", "IS450", "IT475"), G("C5", 1, "CS490", "SE485", "IT485"),
                       "IT491", "IT495"]},
    }},
    "SE": {None: {
        1: {"fall": ["SE101", "CS100", "NT110", "MA120", "NT111"],
            "spring": ["CS101", "CS120", "CS105", "MA105", "NT112"]},
        2: {"fall": ["CS202", "IT250", "CS215", "SE222", "NT213"],
            "spring": ["CS203", "CS230", "CS130", "MA273", "IT354"]},
        3: {"fall": ["SE310", "SE311", "IT230", "CS360", G("A1", 1, "CS322", "CS320")],
            "spring": ["SE321", "SE330", "IT355", "CS330", G("B1", 1, "CS375", "SE350", "IT375")]},
        4: {"fall": ["SE425", "NT475", "MG470", G("B2", 2, "IS460", "CS420", "IT470", "IT465", "SE455")],
            "spring": ["IT382", "IT390", G("B4", 1, "CS440", "IS450", "IT475"),
                       G("B5", 1, "CS490", "SE485", "IT485"), "SE491", "SE495"]},
    }},
    "RVI": {None: {
        1: {"fall": ["CS100", "NT110", "MA120", "AD174", "NT111"],
            "spring": ["CS130", "CS106", "CS105", "NT112", "AD185", "AD110"]},
        2: {"fall": ["CS101", "AD220", "CS232", "NT213", G("E1", 1, "IT250", "IT354")],
            "spring": ["CS202", "CS233", "AD273", "MA273", "AD330", "AD140"]},
        3: {"fall": ["CS215", "AD323", "SE201", "AD356", "IT390"],
            "spring": ["CS230", G("E3", 1, "CS361", "IT355", "CS365"),
                       G("E4", 2, "CS120", "CS203", "NT475", "SE425", "CS330", "MG470", "CS445")]},
        4: {"fall": ["AD369", "AD165", "CS320", "AD477"],
            "spring": [G("E6", 2, "CS450", "AD425", "CS440", "AD462"), "CS491", "CS495"]},
    }},
    "IOM": {None: {
        1: _FM_Y1,
        2: {"fall": ["MG210", "MG220", "MK201", "OM225", "NT214"],
            "spring": ["MG215", "MG225", "OM270", "OM275", "OM285"]},
        3: {"fall": ["MG315", "MG325", "MG335", "OM326", "OM346", "MG380"],
            "spring": ["OM365", "OM347", "OM330", "OM360", "OM385", G("I1", 2, "MG321", "MG415", "MG470", "IS460")]},
        4: {"fall": ["OM447", G("I3", 2, "OM448", "OM445", "MG435", "OM435", "OM480"),
                     G("I5", 2, "OM471", "MG445", "MG440", "MG475", "MG450")],
            "spring": ["MG490", "MG491", "MG495"]},
    }},
    "DBM": {None: {
        1: _FM_Y1,
        2: {"fall": ["MG210", "MG220", "MK201", "OM225", "NT214"],
            "spring": ["MG215", "MG225", "MK260", "MG240", "MK220"]},
        3: {"fall": ["MG315", "MG325", "MK325", "MK320", "MG380"],
            "spring": ["OM365", "MK343", "MK345", "MK355", "MG320"]},
        4: {"fall": ["MK410", G("D1", 2, "MG321", "MG415", "MG470", "MG480"),
                     G("D3", 2, "MK441", "OM445", "MG435", "MK486", "MK451")],
            "spring": [G("D5", 2, "MK400", "MG445", "MK442", "MG475", "MG450"), "MG490", "MG491", "MG495"]},
    }},
    "GD": {None: {
        1: {"fall": ["AD101", "AD120", "AD108", "AD110", "NT111"],
            "spring": ["AD102", "AD125", "AD162", "AD111", "NT112"]},
        2: {"fall": ["AD204", "AD325", "AD211", "AD250", "NT215"],
            "spring": ["AD311", "AD240", "AD206", "AD115", "AD112"]},
        3: {"fall": ["AD260", "AD321", "AD251", "AD201"],
            "spring": ["AD322", "AD310", "AD355", "AD170"]},
        4: {"fall": ["AD312", "AD385", "AD372", "AD415", G("G1", 1, "AD261", "AD165")],
            "spring": ["AD340", "AD411", G("G2", 1, "AD156", "AD330", "AD352", "AD369", "MK230"), "AD491", "AD495"]},
    }},
    "DIM": {
        None: {
            1: {"fall": ["AD103", "AD165", "AD108", "AD110", "NT111"],
                "spring": ["AD270", "AD125", "AD102", "AD111", "NT112"]},
            2: {"fall": ["AD261", "AD350", "AD251", "AD250", "NT215"],
                "spring": ["AD262", "AD352", "AD156", "AD112"]},
        },
        "DIM-IMA": {
            3: {"fall": ["AD356", "AD281", "AD201", G("M1", 1, "AD211", "IT101")],
                "spring": ["AD331", "AD434", "AD255"]},
            4: {"fall": ["AD370", "AD332", "AD385", G("M2", 1, "AD415", "AD260")],
                "spring": [G("M3", 1, "AD340", "OM323"), G("M4", 1, "AD170", "AD240"), "AD330", "AD492", "AD496"]},
        },
        "DIM-DVI": {
            3: {"fall": ["AD174", "AD185", "AD220", "AD201"],
                "spring": ["AD368", "AD369", "AD373"]},
            4: {"fall": ["AD455", "AD356", "AD385"],
                "spring": ["AD330", "AD255", "AD492", "AD496"]},
        },
    },
    "INSS": {None: {
        1: {"fall": ["CS515", "SE515", G("IZB", 3, "CS565", "CS520", "SE535", "CS525", "SE560", "CS541", "SE520",
                                         "SE525", "SE540", "SE545", "SE575", "SE570", "SE580", "SE573", "SE565",
                                         "OM545")],
            "spring": ["SE585", "SE590", "SE595", "SE596"]},
    }},
    "ITS": {
        None: {1: {"spring": ["IT585", "IT590", "IT595", "IT596"]}},
        "ITS-IS": {1: {"fall": ["IS515", "IS525", "CS515",
                                G("IZB1", 2, "IS545", "IS556", "IS570", "IS501", "IS566", "CS565", "OM545")]}},
        "ITS-SB": {1: {"fall": ["CS531", "CS532", "CS505",
                                G("IZB2", 2, "CS533", "CS534", "CS545", "CS538", "OM545")]}},
    },
    "MDB": {None: {
        1: {"fall": ["MG500", "MG510", G("IZB1", 3, "MG515", "MG525", "MG530", "MK515", "MK520", "MK525")],
            "spring": [G("IZB2", 1, "MG535", "MG545", "NT500"), "MG580", "MG591", "MG594", "MG595"]},
    }},
    "VK": {None: {
        1: {"fall": ["AD505", "AD510", G("IZB", 3, "AD520", "AD525", "AD530", "AD535", "AD540", "AD545",
                                         "AD550", "AD565", "AD575")],
            "spring": ["AD580", "AD594", "AD595"]},
    }},
}

# illustrative prerequisites: (course, required course)
PREREQUISITES = [
    ("CS101", "CS100"), ("CS202", "CS101"), ("CS203", "CS202"), ("CS322", "CS202"), ("CS330", "CS202"),
    ("IT355", "IT354"), ("IT354", "CS105"), ("IT250", "CS101"), ("CS420", "CS360"), ("CS375", "MA273"),
    ("CS490", "CS375"), ("MA273", "MA104"), ("NT112", "NT111"), ("NT213", "NT112"), ("NT214", "NT112"),
    ("NT215", "NT112"), ("SE222", "SE101"), ("SE310", "CS202"), ("SE311", "SE222"), ("SE321", "SE310"),
    ("SE485", "SE350"), ("IT485", "IT382"), ("IT470", "IT382"), ("IT465", "IT354"), ("CS233", "CS232"),
    ("CS232", "CS106"), ("AD462", "AD220"), ("CS361", "CS233"),
    ("MK325", "MK201"), ("MK343", "MK325"), ("MK410", "MK343"), ("MG335", "MG325"), ("OM347", "OM275"),
    ("OM447", "OM347"), ("MG450", "MG215"),
    ("AD102", "AD101"), ("AD204", "AD102"), ("AD311", "AD211"), ("AD411", "AD311"), ("AD322", "AD321"),
    ("AD312", "AD310"), ("AD352", "AD251"), ("AD262", "AD261"), ("AD332", "AD331"), ("AD240", "AD325"),
]

ROOMS = [
    # location, code, name, type, capacity  (illustrative)
    (1, "A1", "Amfiteatar", "amphitheater", 150),
    (1, "201", "Sala 201", "amphitheater", 80),
    (1, "101", "Učionica 101", "classroom", 40), (1, "102", "Učionica 102", "classroom", 40),
    (1, "103", "Učionica 103", "classroom", 36), (1, "104", "Učionica 104", "classroom", 36),
    (1, "105", "Učionica 105", "classroom", 32), (1, "106", "Učionica 106", "classroom", 32),
    (1, "107", "Učionica 107", "classroom", 30), (1, "108", "Učionica 108", "classroom", 30),
    (1, "L1", "Računarska laboratorija 1", "computer_lab", 28),
    (1, "L2", "Računarska laboratorija 2", "computer_lab", 28),
    (1, "L3", "Računarska laboratorija 3", "computer_lab", 24),
    (1, "L4", "Računarska laboratorija 4", "computer_lab", 24),
    (1, "L5", "Računarska laboratorija 5", "computer_lab", 24),
    (1, "S1", "Dizajn studio 1", "design_studio", 20), (1, "S2", "Dizajn studio 2", "design_studio", 20),
    (1, "S3", "Dizajn studio 3", "design_studio", 18),
    (2, "NA", "Velika sala", "amphitheater", 80),
    (2, "N1", "Učionica N1", "classroom", 32), (2, "N2", "Učionica N2", "classroom", 32),
    (2, "N3", "Učionica N3", "classroom", 28), (2, "N4", "Učionica N4", "classroom", 28),
    (2, "NL1", "Računarska laboratorija N1", "computer_lab", 24),
    (2, "NL2", "Računarska laboratorija N2", "computer_lab", 24),
    (2, "NS1", "Dizajn studio N1", "design_studio", 18),
]

# illustrative
SCHOLARSHIP_TYPES = [
    ("IZUZETAN", "Stipendija za izuzetan uspeh",
     "Za studente sa prosečnom ocenom najmanje 9,50 u prethodnoj godini studija", 100),
    ("ODLICAN", "Stipendija za odličan uspeh",
     "Za studente sa prosečnom ocenom najmanje 9,00 u prethodnoj godini studija", 50),
    ("VRLO_DOBAR", "Popust za vrlo dobar uspeh",
     "Za studente sa prosečnom ocenom najmanje 8,50 u prethodnoj godini studija", 25),
    ("SPORT", "Sportska stipendija", "Za studente koji su aktivni vrhunski sportisti", 50),
    ("SOCIJALNA", "Stipendija za socijalnu uključenost",
     "Za studente iz osetljivih grupa, u skladu sa Pravilnikom o socijalnoj društvenoj uključenosti", 50),
    ("PORODICA", "Popust za člana porodice", "Za studente čiji brat ili sestra studira na Univerzitetu", 10),
]

# Prilog 3, Odluka o školarini 2025/2026 (real)
FEE_ITEMS = [
    ("ADM_UPIS", "Administrativni troškovi pri upisu", 1000, "RSD"),
    ("POT_STATUS", "Potvrda o statusu studenta", 300, "RSD"),
    ("POT_STATUS_EN", "Potvrda o statusu studenta na engleskom jeziku", 1000, "RSD"),
    ("POT_ISPITI", "Potvrda o položenim ispitima", 3000, "RSD"),
    ("POT_ISPITI_EN", "Potvrda o položenim ispitima (na engleskom)", 8000, "RSD"),
    ("NAST_PLAN", "Nastavni plan", 4000, "RSD"),
    ("NAST_PLAN_OPIS", "Nastavni plan sa detaljnim opisom predmeta", 8000, "RSD"),
    ("POLAGANJE", "Polaganje ispita", 1500, "RSD"),
    ("NAKNADNA_PRIJAVA", "Naknadna prijava ispita", 2000, "RSD"),
    ("PONISTAVANJE", "Poništavanje ispita", 1500, "RSD"),
    ("PROMENA_TERMINA", "Promena termina ispita iz A u B", 2000, "RSD"),
    ("ROK_NOV", "Polaganje ispita u novembarskom roku", 5000, "RSD"),
    ("ROK_DEC", "Polaganje ispita u decembarskom roku", 5000, "RSD"),
    ("VRACANJE", "Vraćanje na sistem", 5000, "RSD"),
    ("IZBORNI", "Promena izbornog predmeta", 3000, "RSD"),
    ("DUPLIKAT_INDEKS", "Izdavanje duplikata (indeks)", 1000, "RSD"),
    ("PREBACIVANJE", "Prebacivanje na Internet/tradicionalnu nastavu", 5000, "RSD"),
    ("PROMENA_SMERA", "Promena smera", 5000, "RSD"),
    ("ODBRANA_OAS", "Odbrana završnog rada na OAS", 20000, "RSD"),
    ("DIPLOMA_OAS", "Diploma o završenim OAS", 8000, "RSD"),
    ("UVERENJE_OAS", "Uverenje o završenim OAS", 3000, "RSD"),
    ("ODBRANA_MAS", "Odbrana završnog rada na MAS", 20000, "RSD"),
    ("DIPLOMA_MAS", "Diploma o završenim MAS", 8000, "RSD"),
    ("UVERENJE_MAS", "Uverenje o završenim MAS", 3000, "RSD"),
    ("UVERENJE_MAS_EN", "Uverenje o završenim MAS na engleskom jeziku", 3000, "RSD"),
    ("DIPLOMA_MAS_EN", "Diploma na engleskom jeziku MAS", 8000, "RSD"),
    ("ISPISIVANJE", "Ispisivanje", 10000, "RSD"),
    ("DIF_ISPIT", "Diferencijalni ispit sa predispitnim obavezama", 150, "EUR"),
    ("PONOVLJEN", "Ponovljen ispit OAS/MAS", 150, "EUR"),
    ("PRENET", "Prenet ispit OAS/MAS", 150, "EUR"),
    ("VAN_ROKA", "Polaganje ispita van ispitnog roka", 150, "EUR"),
    ("APSOLVENT2", "Apsolvent 2", 150, "EUR"),
]

# partner companies listed on metropolitan.ac.rs (real names); city and industry
COMPANIES = [
    ("ComTrade IT Solutions and Services", "Beograd", "IT usluge"),
    ("Atos IT Solutions and Services", "Beograd", "IT usluge"),
    ("SAP West Balkans", "Beograd", "Poslovni softver"),
    ("Endava", "Beograd", "Razvoj softvera"),
    ("Seven Bridges Genomics", "Beograd", "Bioinformatika"),
    ("Edeja Software", "Beograd", "Razvoj softvera"),
    ("Development and Testing Center", "Beograd", "Testiranje softvera"),
    ("Engineering Software Lab", "Beograd", "Razvoj softvera"),
    ("High Tech Engineering Center", "Beograd", "Inženjering"),
    ("PSR Engineering Solutions", "Beograd", "Inženjering"),
    ("Sport Vision", "Beograd", "Maloprodaja"),
    ("Philip Morris Services", "Beograd", "Poslovne usluge"),
    ("FCB Afirma", "Beograd", "Marketing i komunikacije"),
    ("HyperCube", "Niš", "Razvoj softvera"),
    ("IngSoftware", "Niš", "Razvoj softvera"),
    ("Innovative Software Technologies", "Niš", "Razvoj softvera"),
    ("Kirey", "Niš", "IT usluge"),
    ("Miticon", "Niš", "Razvoj softvera"),
    ("Peaksel", "Niš", "Razvoj softvera"),
    ("Prime Software", "Niš", "Razvoj softvera"),
    ("Canic Code Lab", "Niš", "Razvoj softvera"),
    ("Deli – prostori za kreativno delovanje", "Niš", "Kreativna industrija"),
]
COMPANIES_BY_FIELD = {
    1: ["ComTrade IT Solutions and Services", "Atos IT Solutions and Services", "SAP West Balkans", "Endava",
        "Seven Bridges Genomics", "Edeja Software", "Development and Testing Center", "Engineering Software Lab",
        "High Tech Engineering Center", "PSR Engineering Solutions", "HyperCube", "IngSoftware",
        "Innovative Software Technologies", "Kirey", "Miticon", "Peaksel", "Prime Software", "Canic Code Lab"],
    2: ["Sport Vision", "Philip Morris Services", "FCB Afirma", "SAP West Balkans", "Atos IT Solutions and Services",
        "ComTrade IT Solutions and Services"],
    3: ["FCB Afirma", "Deli – prostori za kreativno delovanje", "Edeja Software", "Sport Vision", "Canic Code Lab"],
}

SURVEY_QUESTIONS = [
    # no, text, target, source
    (1, "Ciljevi i sadržaj predmeta su jasno predstavljeni", "course"),                       # illustrative
    (2, "Kriterijumi ocenjivanja su jasni i unapred dati", "course"),                         # real
    (3, "Ocenjivanje se vrši objektivno", "course"),                                          # real
    (4, "Materijali za učenje na LAMS-u su korisni i dostupni", "course"),                    # illustrative
    (5, "Obim predispitnih obaveza je primeren broju ESPB", "course"),                         # illustrative
    (6, "Zadovoljan sam nastavom na predmetu", "course"),                                      # real
    (7, "Predavanja su dobro organizovana", "lecturer"),                                       # illustrative
    (8, "Nastavnik jasno i razumljivo izlaže gradivo", "lecturer"),                            # illustrative
    (9, "Nastavnik je dostupan za konsultacije", "lecturer"),                                  # illustrative
    (10, "Zadovoljan sam radom nastavnika", "lecturer"),                                       # real
    (11, "Vežbe su dobro organizovane", "assistant"),                                          # illustrative
    (12, "Bio sam u mogućnosti da se obratim asistentu kada mi je bilo potrebno", "assistant"),  # real
    (13, "Dobio sam komentare i savete koji su mi pomogli da razjasnim nejasno", "assistant"),   # real
    (14, "Zadovoljan sam radom asistenta", "assistant"),                                       # illustrative
]

# students per enrollment cohort: (program, campus, mode) -> count (synthetic, roughly
# proportional to the 2023/24 enrollment of the three faculties)
COHORT_SIZES = {
    ("IT", "Beograd", "traditional"): 34, ("IT", "Beograd", "online"): 14, ("IT", "Niš", "traditional"): 14,
    ("SE", "Beograd", "traditional"): 26, ("SE", "Beograd", "online"): 10, ("SE", "Niš", "traditional"): 10,
    ("RVI", "Beograd", "traditional"): 16, ("RVI", "Beograd", "online"): 4, ("RVI", "Niš", "traditional"): 8,
    ("IOM", "Beograd", "traditional"): 10, ("IOM", "Beograd", "online"): 5,
    ("DBM", "Beograd", "traditional"): 14, ("DBM", "Beograd", "online"): 6, ("DBM", "Niš", "traditional"): 6,
    ("GD", "Beograd", "traditional"): 14, ("GD", "Beograd", "online"): 4, ("GD", "Niš", "traditional"): 6,
    ("DIM", "Beograd", "traditional"): 8, ("DIM", "Beograd", "online"): 2,
    ("INSS", "Beograd", "traditional"): 12, ("INSS", "Beograd", "online"): 6,
    ("ITS", "Beograd", "traditional"): 10, ("ITS", "Beograd", "online"): 5,
    ("MDB", "Beograd", "traditional"): 6, ("MDB", "Beograd", "online"): 3,
    ("VK", "Beograd", "traditional"): 5,
}

# teachers per department: (full prof, associate prof, assistant prof, teaching assistants)
STAFFING = {
    "KSI": (2, 2, 2, 3), "KIT": (2, 2, 2, 3), "KRN": (2, 2, 3, 4), "KRI": (1, 1, 2, 3), "KOP": (1, 2, 2, 3),
    "KMN": (2, 2, 1, 2), "KMK": (1, 1, 2, 2), "KOM": (1, 1, 1, 2), "KGD": (2, 1, 2, 3), "KIM": (1, 2, 1, 3),
}

STAFF_UNITS = [
    # unit, campus, count
    ("student_services", 1, 4), ("student_services", 2, 2), ("finance", 1, 2),
    ("it_services", 1, 2), ("career_center", 1, 1), ("career_center", 2, 1), ("quality_office", 1, 1),
]

# thesis title building blocks, per faculty
THESIS_TEMPLATES = {
    1: ["Razvoj {app} za {domain} primenom {tech}",
        "Primena {method} u {domain2}",
        "Projektovanje i implementacija {app} za {domain}",
        "Analiza i poređenje {tech2} za {purpose}",
        "Bezbednost {sys} u {domain2}"],
    2: ["Uticaj {mtopic} na poslovanje {company}",
        "Primena {mmethod} u {industry}",
        "Strategija {mtopic2} za {company_acc}",
        "Analiza {mtopic} u {industry} u Srbiji"],
    3: ["Vizuelni identitet {brand}",
        "Dizajn korisničkog iskustva {app}",
        "Ilustracija i {medium} u {context}",
        "Razvoj karaktera i okruženja za {game}"],
}
THESIS_WORDS = {
    "app": ["veb aplikacije", "mobilne aplikacije", "informacionog sistema", "REST servisa", "platforme"],
    "domain": ["upravljanje rezervacijama", "evidenciju studenata", "praćenje zaliha", "zakazivanje termina",
               "upravljanje projektima", "onlajn kupovinu", "praćenje treninga", "upravljanje voznim parkom"],
    "domain2": ["zdravstvu", "obrazovanju", "e-trgovini", "bankarstvu", "logistici", "poljoprivredi", "turizmu"],
    "tech": ["Spring Boot okvira", "React biblioteke", "Angular okvira", "Flutter okvira", "mikroservisne arhitekture",
             "jezika Kotlin", "platforme .NET"],
    "method": ["mašinskog učenja", "dubokih neuronskih mreža", "velikih jezičkih modela", "računarskog vida",
               "blokčejn tehnologije", "robotske automatizacije procesa"],
    "tech2": ["relacionih i NoSQL baza podataka", "radnih okvira za razvoj veb aplikacija",
              "klaud platformi", "alata za kontinualnu integraciju"],
    "purpose": ["razvoj skalabilnih sistema", "analitiku podataka", "razvoj mobilnih aplikacija"],
    "sys": ["veb aplikacija", "IoT sistema", "računarskih mreža", "klaud infrastrukture"],
    "mtopic": ["digitalne transformacije", "digitalnog marketinga", "upravljanja talentima",
               "održivog poslovanja", "upravljanja lancem snabdevanja"],
    "mtopic2": ["digitalnog marketinga", "razvoja brenda", "ulaska na inostrano tržište", "digitalne transformacije"],
    "company": ["malih i srednjih preduzeća", "startap kompanija", "maloprodajnih lanaca", "IT kompanija"],
    "company_acc": ["mala i srednja preduzeća", "startap kompanije", "maloprodajne lance", "IT kompanije"],
    "mmethod": ["poslovne analitike", "agilnog upravljanja projektima", "lean pristupa", "veštačke inteligencije"],
    "industry": ["maloprodaji", "proizvodnji", "bankarstvu", "turizmu", "IT industriji"],
    "brand": ["kulturne institucije", "lokalnog proizvođača hrane", "festivala savremene umetnosti",
              "nevladine organizacije", "sportskog kluba"],
    "medium": ["animacija", "tipografija", "motion grafika"],
    "context": ["edukativnim publikacijama", "kampanjama društvene odgovornosti", "digitalnim medijima"],
    "game": ["avanturističku video igru", "edukativnu igru za decu", "mobilnu logičku igru"],
}
