-- PostgreSQL schema "uni": information system of Univerzitet Metropolitan
-- (campuses in Belgrade and Niš). Text values in data are in Serbian.

-- University campuses: Beograd (Tadeuša Košćuška 63) and Niš (Bulevar Svetog Cara Konstantina 80A). Online students belong to the Beograd campus
CREATE TABLE location (
  location_id integer PRIMARY KEY,
  city text NOT NULL,
  address text NOT NULL,
  postal_code text NOT NULL,
  phone text NOT NULL,
  UNIQUE(city)
);

-- Faculties: FIT (Fakultet informacionih tehnologija), FM (Fakultet za menadžment), FDU (Fakultet digitalnih umetnosti)
CREATE TABLE faculty (
  faculty_id integer PRIMARY KEY,
  code text NOT NULL,
  name text NOT NULL,  -- Faculty name in Serbian
  name_en text NOT NULL,
  dean_teacher_id integer REFERENCES teacher(teacher_id),  -- Teacher who is currently the dean (dekan) of this faculty
  UNIQUE(code)
);

-- Departments (katedre) inside a faculty; every teacher and every course belongs to one department
CREATE TABLE department (
  department_id integer PRIMARY KEY,
  faculty_id integer REFERENCES faculty(faculty_id) NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  head_teacher_id integer REFERENCES teacher(teacher_id),  -- Head of department (šef katedre)
  UNIQUE(code)
);

-- Accredited study programs. bachelor = osnovne akademske studije (OAS, 4 years), master = master akademske studije (MAS, 1 year, 60 ECTS)
CREATE TABLE study_program (
  program_id integer PRIMARY KEY,
  faculty_id integer REFERENCES faculty(faculty_id) NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  name_en text NOT NULL,
  level text NOT NULL,  -- values: bachelor, master
  ects_total smallint NOT NULL,  -- Total ECTS (ESPB) credits needed to complete the program
  duration_years smallint NOT NULL,
  degree_title text NOT NULL,  -- Professional title awarded (stručni naziv), e.g. Diplomirani inženjer softvera
  UNIQUE(code)
);

-- Modules / specializations (modul, smer) of a study program, e.g. Sajber bezbednost in the master program Informacione tehnologije i sistemi
CREATE TABLE program_module (
  module_id integer PRIMARY KEY,
  program_id integer REFERENCES study_program(program_id) NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  name_en text NOT NULL,
  from_year smallint NOT NULL,  -- Year of study from which the module curriculum applies
  UNIQUE(code)
);

-- Academic (school) years, e.g. 2025/2026, from October 1 to September 30. Fall semester (jesenji) runs October-January, spring semester (prolećni) February-June
CREATE TABLE academic_year (
  academic_year_id integer PRIMARY KEY,
  label text NOT NULL,
  start_date date NOT NULL,
  end_date date NOT NULL,
  is_current boolean NOT NULL,
  UNIQUE(label)
);

-- Official yearly tuition (školarina) in EUR per program, campus and academic year. A program is offered in Niš only if it has a Niš row. Niš prices are discounted, and the discount can be lost for missing classes
CREATE TABLE tuition_fee (
  program_id integer REFERENCES study_program(program_id) NOT NULL,
  location_id integer REFERENCES location(location_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  annual_fee_eur numeric(8,2) NOT NULL,
  PRIMARY KEY (program_id, location_id, academic_year_id)
);

-- Courses (predmeti). Code = area prefix + 3 digits: CS/IT/SE/IS computing, MA mathematics, NT languages and general subjects, MG/MK/OM management, marketing and operations, AD digital arts. First digit is the year of study, 5 = master. Example: IT250 Baze podataka
CREATE TABLE course (
  course_id integer PRIMARY KEY,
  code text NOT NULL,
  name text NOT NULL,  -- Course name in Serbian
  name_en text NOT NULL,
  ects smallint NOT NULL,  -- ECTS (ESPB) credits of the course
  hours_lecture smallint NOT NULL,  -- Weekly hours of lectures (predavanja)
  hours_exercise smallint NOT NULL,  -- Weekly hours of exercises (vežbe)
  course_kind text NOT NULL,  -- values: regular, internship, thesis; regular = graded by pre-exam obligations and exam; internship = stručna praksa (completed through the internship table); thesis = završni rad (graded at the thesis defense)
  department_id integer REFERENCES department(department_id) NOT NULL,  -- Department (katedra) responsible for the course; the faculty is department.faculty_id
  UNIQUE(code)
);

-- Group of elective courses (izborni blok) in a program: the student picks choose_count courses from the group
CREATE TABLE elective_group (
  elective_group_id integer PRIMARY KEY,
  program_id integer REFERENCES study_program(program_id) NOT NULL,
  module_id integer REFERENCES program_module(module_id),
  code text NOT NULL,
  year_of_study smallint NOT NULL,
  semester text NOT NULL,  -- values: fall, spring
  choose_count smallint NOT NULL
);

-- Study plan (nastavni plan): which courses belong to which program (and module), in which year and semester. module_id NULL = common to all modules
CREATE TABLE curriculum (
  curriculum_id integer PRIMARY KEY,
  program_id integer REFERENCES study_program(program_id) NOT NULL,
  module_id integer REFERENCES program_module(module_id),
  course_id integer REFERENCES course(course_id) NOT NULL,
  year_of_study smallint NOT NULL,
  semester text NOT NULL,  -- values: fall, spring
  course_type text NOT NULL,  -- values: mandatory, elective
  elective_group_id integer REFERENCES elective_group(elective_group_id)
);

-- Recommended prior courses (preduslovi): required_course_id should be passed before taking course_id
CREATE TABLE course_prerequisite (
  course_id integer REFERENCES course(course_id) NOT NULL,
  required_course_id integer REFERENCES course(course_id) NOT NULL,
  PRIMARY KEY (course_id, required_course_id)
);

-- Teaching staff: professors and teaching assistants
CREATE TABLE teacher (
  teacher_id integer PRIMARY KEY,
  first_name text NOT NULL,
  last_name text NOT NULL,
  title text NOT NULL,  -- values: teaching_assistant, assistant_professor, associate_professor, full_professor; Academic title: teaching_assistant (saradnik u nastavi), assistant_professor (docent), associate_professor (vanredni profesor), full_professor (redovni profesor)
  department_id integer REFERENCES department(department_id) NOT NULL,
  location_id integer REFERENCES location(location_id) NOT NULL,  -- Campus where the teacher mainly works
  email text NOT NULL,
  phone text,
  personal_id character(13) NOT NULL,  -- JMBG - personal identification number (sensitive)
  hire_date date NOT NULL,
  UNIQUE(email),
  UNIQUE(personal_id)
);

-- Non-teaching staff
CREATE TABLE staff (
  staff_id integer PRIMARY KEY,
  first_name text NOT NULL,
  last_name text NOT NULL,
  unit text NOT NULL,  -- values: student_services, finance, it_services, career_center, quality_office; student_services = studentska služba, finance = finansijska služba, it_services = IT služba, career_center = centar za razvoj karijere (stručna praksa), quality_office = kancelarija za kvalitet (ankete)
  location_id integer REFERENCES location(location_id) NOT NULL,
  email text NOT NULL,
  phone text,
  UNIQUE(email)
);

-- Rooms on each campus: amphitheater (amfiteatar), classroom (učionica), computer_lab (računarska laboratorija), design_studio (dizajn studio)
CREATE TABLE room (
  room_id integer PRIMARY KEY,
  location_id integer REFERENCES location(location_id) NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  room_type text NOT NULL,  -- values: amphitheater, classroom, computer_lab, design_studio
  capacity smallint NOT NULL,
  UNIQUE(location_id, code)
);

-- Students
CREATE TABLE student (
  student_id integer PRIMARY KEY,
  index_number text NOT NULL,  -- Student index number (broj indeksa), a sequential 4-digit number unique across the university
  first_name text NOT NULL,
  last_name text NOT NULL,
  personal_id character(13) NOT NULL,  -- JMBG - personal identification number (sensitive)
  date_of_birth date NOT NULL,
  gender character(1) NOT NULL,  -- values: M, F
  email text NOT NULL,
  phone text,
  address text,  -- Home address (sensitive)
  city text,  -- Home town (sensitive)
  program_id integer REFERENCES study_program(program_id) NOT NULL,
  module_id integer REFERENCES program_module(module_id),
  enrollment_year smallint NOT NULL,  -- Calendar year of the first enrollment in the program
  year_of_study smallint NOT NULL,  -- Current (or last) year of study
  study_mode text NOT NULL,  -- values: traditional, online; traditional = classes on campus, online = internet studies (studije na daljinu) through LAMS; exams are taken on campus
  location_id integer REFERENCES location(location_id) NOT NULL,  -- Campus of the student; online students belong to Beograd
  status text NOT NULL,  -- values: active, graduated, dropped_out; active, graduated (diplomirao), dropped_out (ispisan)
  graduation_date date,
  UNIQUE(index_number),
  UNIQUE(personal_id),
  UNIQUE(email)
);

-- Enrollment of a student into a year of study for one academic year (upis godine)
CREATE TABLE year_enrollment (
  year_enrollment_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  year_of_study smallint NOT NULL,
  enrollment_type text NOT NULL,  -- values: first_time, next_year, repeat_year, thesis_extension; first_time = prvi upis, next_year = upis u narednu godinu, repeat_year = obnova godine, thesis_extension = produžetak radi završnog rada
  study_mode text NOT NULL,  -- values: traditional, online
  location_id integer REFERENCES location(location_id) NOT NULL,
  payment_plan text NOT NULL,  -- values: annual, installments; annual = jednokratno (100% by October 15); installments = 20% advance at enrollment, then 20% by October 1, 30% by January 1 and 30% by April 1
  annual_fee_eur numeric(8,2) NOT NULL,  -- Tuition the student owes for this academic year in EUR, after any scholarship discount (sensitive)
  enrolled_on date NOT NULL,
  UNIQUE(student_id, academic_year_id)
);

-- Types of scholarships and tuition discounts (stipendije i popusti)
CREATE TABLE scholarship_type (
  scholarship_type_id integer PRIMARY KEY,
  code text NOT NULL,
  name text NOT NULL,
  description text NOT NULL,
  discount_percent smallint NOT NULL,
  UNIQUE(code)
);

-- Scholarship or discount awarded to a student for one academic year (sensitive)
CREATE TABLE student_scholarship (
  student_id integer REFERENCES student(student_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  scholarship_type_id integer REFERENCES scholarship_type(scholarship_type_id) NOT NULL,
  awarded_on date NOT NULL,
  PRIMARY KEY (student_id, academic_year_id)
);

-- Tuition payments actually made, in EUR (sensitive). An installment that has no row has not been paid yet
CREATE TABLE tuition_payment (
  payment_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  installment text NOT NULL,  -- values: annual, advance, installment_1, installment_2, installment_3; annual = whole year at once; advance (avans 20%), installment_1 (20%, due Oct 1), installment_2 (30%, due Jan 1), installment_3 (30%, due Apr 1)
  amount_eur numeric(8,2) NOT NULL,
  due_date date NOT NULL,
  paid_on date NOT NULL,
  method text NOT NULL,  -- values: bank_transfer, card, cash
  UNIQUE(student_id, academic_year_id, installment)
);

-- Official price list of administrative services (cenovnik usluga), e.g. Potvrda o statusu studenta 300 RSD
CREATE TABLE fee_item (
  fee_item_id integer PRIMARY KEY,
  code text NOT NULL,
  name text NOT NULL,
  amount numeric(10,2) NOT NULL,
  currency text NOT NULL,  -- values: RSD, EUR
  UNIQUE(code)
);

-- Student requests to the student services (zahtevi studentskoj službi): certificates, exam cancellation, change of elective course etc., each with a fee from fee_item
CREATE TABLE service_request (
  request_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  fee_item_id integer REFERENCES fee_item(fee_item_id) NOT NULL,
  requested_on date NOT NULL,
  status text NOT NULL,  -- values: submitted, in_progress, completed, rejected
  processed_by integer REFERENCES staff(staff_id),  -- Staff member who handled the request
  completed_on date
);

-- A course taught in a specific academic year, semester and campus. Online students attend the Beograd offering
CREATE TABLE course_offering (
  offering_id integer PRIMARY KEY,
  course_id integer REFERENCES course(course_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  semester text NOT NULL,  -- values: fall, spring
  location_id integer REFERENCES location(location_id) NOT NULL,
  UNIQUE(course_id, academic_year_id, semester, location_id)
);

-- Who teaches a course offering
CREATE TABLE teaching_assignment (
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,
  assignment_role text NOT NULL,  -- values: lecturer, assistant; lecturer = professor giving lectures (predavanja), assistant = runs exercises (vežbe)
  PRIMARY KEY (offering_id, teacher_id)
);

-- Weekly timetable (raspored časova) of the current semester
CREATE TABLE class_session (
  session_id integer PRIMARY KEY,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  session_type text NOT NULL,  -- values: lecture, exercise
  teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,
  weekday smallint NOT NULL,  -- 1 = Monday ... 5 = Friday
  start_time time without time zone NOT NULL,
  end_time time without time zone NOT NULL,
  room_id integer REFERENCES room(room_id) NOT NULL
);

-- A student attending a course offering (upisan predmet)
CREATE TABLE enrollment (
  enrollment_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  enrolled_on date NOT NULL,
  is_carried_over boolean NOT NULL,  -- true = course not passed in an earlier year and taken again (preneti predmet)
  UNIQUE(student_id, offering_id)
);

-- Attendance record (evidencija prisustva) of traditional students in the current semester; a semester has 15 teaching weeks
CREATE TABLE attendance (
  session_id integer REFERENCES class_session(session_id) NOT NULL,
  enrollment_id integer REFERENCES enrollment(enrollment_id) NOT NULL,
  week_no smallint NOT NULL,
  class_date date NOT NULL,
  status text NOT NULL,  -- values: present, absent, excused; present (prisutan), absent (odsutan), excused (opravdano odsutan)
  PRIMARY KEY (session_id, enrollment_id, week_no)
);

-- Pre-exam obligations (predispitne obaveze) defined by the teacher for a course offering. Their max_points add up to at most 70
CREATE TABLE assessment_component (
  component_id integer PRIMARY KEY,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  name text NOT NULL,
  component_type text NOT NULL,  -- values: project, seminar_paper, homework, test, activity, lab; project (projekat), seminar_paper (seminarski rad), homework (domaći zadatak), test (kolokvijum), activity (aktivnost na nastavi), lab (laboratorijske vežbe)
  max_points numeric(5,2) NOT NULL
);

-- Points a student earned on a pre-exam obligation
CREATE TABLE component_score (
  component_id integer REFERENCES assessment_component(component_id) NOT NULL,
  enrollment_id integer REFERENCES enrollment(enrollment_id) NOT NULL,
  points numeric(5,2) NOT NULL,
  graded_on date NOT NULL,
  PRIMARY KEY (component_id, enrollment_id)
);

-- Exam periods (ispitni rokovi) of an academic year. Regular: January (januarski), June (junski), September (septembarski), October (oktobarski). Extra, paid separately: November (novembarski) and December (decembarski), for exams from earlier years
CREATE TABLE exam_period (
  exam_period_id integer PRIMARY KEY,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  name text NOT NULL,  -- values: November, December, January, June, September, October
  is_regular boolean NOT NULL,  -- false = extra exam period with an additional fee (see fee_item)
  start_date date NOT NULL,
  end_date date NOT NULL,
  UNIQUE(academic_year_id, name)
);

-- Scheduled exam (ispit) of a course offering in an exam period
CREATE TABLE exam (
  exam_id integer PRIMARY KEY,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  exam_period_id integer REFERENCES exam_period(exam_period_id) NOT NULL,
  term character(1) NOT NULL,  -- values: A, B; January and June periods have two terms (termin A and termin B); a student registers for one of them
  exam_date date NOT NULL,
  start_time time without time zone NOT NULL,
  room_id integer REFERENCES room(room_id) NOT NULL,
  UNIQUE(offering_id, exam_period_id, term)
);

-- Exam registration (prijava ispita) and its result
CREATE TABLE exam_registration (
  registration_id integer PRIMARY KEY,
  exam_id integer REFERENCES exam(exam_id) NOT NULL,
  enrollment_id integer REFERENCES enrollment(enrollment_id) NOT NULL,
  registered_on date NOT NULL,
  late_registration boolean NOT NULL,  -- Registered after the deadline (naknadna prijava ispita, extra fee)
  status text NOT NULL,  -- values: registered, absent, passed, failed; registered = exam not yet taken, absent = did not show up, passed (položio), failed (pao)
  exam_points numeric(4,2),  -- Points on the exam itself, 0-30
  total_points numeric(5,2),  -- Pre-exam points + exam points, 0-100 (computed automatically)
  grade smallint,  -- Final grade 5-10 (computed automatically). 5 means failed
  UNIQUE(exam_id, enrollment_id)
);

-- Exams passed at another institution and recognized here (priznati ispiti), e.g. after transferring; they count as passed courses with their ECTS
CREATE TABLE exam_recognition (
  recognition_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  course_id integer REFERENCES course(course_id) NOT NULL,
  source_institution text NOT NULL,
  source_course_name text NOT NULL,
  grade smallint NOT NULL,
  decision_date date NOT NULL,
  UNIQUE(student_id, course_id)
);

-- Partner companies where students do their professional internship (stručna praksa)
CREATE TABLE company (
  company_id integer PRIMARY KEY,
  name text NOT NULL,
  city text NOT NULL,
  industry text NOT NULL,
  UNIQUE(name)
);

-- Professional internship (stručna praksa) of a student; completing it passes the internship course (course_kind = internship)
CREATE TABLE internship (
  internship_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  course_id integer REFERENCES course(course_id) NOT NULL,
  company_id integer REFERENCES company(company_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  supervisor_teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,  -- Teacher who supervises the internship on behalf of the faculty
  company_mentor text NOT NULL,  -- Name of the mentor in the company
  start_date date NOT NULL,
  end_date date NOT NULL,
  hours smallint NOT NULL,
  status text NOT NULL  -- values: planned, in_progress, completed
);

-- Final thesis (završni rad). Workflow: topic_submitted (prijava teme, form "Predlog teme završnog rada") -> topic_approved (tema odobrena) -> submitted (rad predat) -> defended (odbranjen, graded 6-10)
CREATE TABLE thesis (
  thesis_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  course_id integer REFERENCES course(course_id) NOT NULL,  -- Thesis course of the program, e.g. SE596 or IT495
  title text NOT NULL,
  mentor_teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,  -- Mentor (predmetni nastavnik) of the thesis
  status text NOT NULL,  -- values: topic_submitted, topic_approved, submitted, defended
  topic_submitted_on date NOT NULL,
  topic_approved_on date,
  submitted_on date,
  defense_date date,
  grade smallint
);

-- Committee for the thesis defense (komisija za odbranu): the mentor, a chair (predsednik) and a member (član)
CREATE TABLE thesis_committee (
  thesis_id integer REFERENCES thesis(thesis_id) NOT NULL,
  teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,
  committee_role text NOT NULL,  -- values: chair, member, mentor
  PRIMARY KEY (thesis_id, teacher_id)
);

-- Student survey on teaching quality (studentska anketa), one per semester
CREATE TABLE survey (
  survey_id integer PRIMARY KEY,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  semester text NOT NULL,  -- values: fall, spring
  opens_on date NOT NULL,
  closes_on date NOT NULL,
  UNIQUE(academic_year_id, semester)
);

-- Survey questions, answered on a 1-5 scale; target says whether the question is about the course, the lecturer or the teaching assistant
CREATE TABLE survey_question (
  question_id integer PRIMARY KEY,
  question_no smallint NOT NULL,
  text text NOT NULL,
  target text NOT NULL,  -- values: course, lecturer, assistant
  UNIQUE(question_no)
);

-- Anonymous survey answers. There is deliberately no student column: answers cannot be linked to students
CREATE TABLE survey_answer (
  answer_id integer PRIMARY KEY,
  survey_id integer REFERENCES survey(survey_id) NOT NULL,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  question_id integer REFERENCES survey_question(question_id) NOT NULL,
  score smallint NOT NULL
);

-- Which student filled in the survey for which course offering (without the answers)
CREATE TABLE survey_participation (
  survey_id integer REFERENCES survey(survey_id) NOT NULL,
  student_id integer REFERENCES student(student_id) NOT NULL,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  submitted_on date NOT NULL,
  PRIMARY KEY (survey_id, student_id, offering_id)
);

-- Weekly consultation hours (konsultacije) of a teacher, in person in a room or online
CREATE TABLE consultation_slot (
  slot_id integer PRIMARY KEY,
  teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  semester text NOT NULL,  -- values: fall, spring
  weekday smallint NOT NULL,
  start_time time without time zone NOT NULL,
  end_time time without time zone NOT NULL,
  mode text NOT NULL,  -- values: in_person, online
  room_id integer REFERENCES room(room_id)
);

-- A student booking a consultation appointment (zakazivanje konsultacija)
CREATE TABLE consultation_booking (
  booking_id integer PRIMARY KEY,
  slot_id integer REFERENCES consultation_slot(slot_id) NOT NULL,
  student_id integer REFERENCES student(student_id) NOT NULL,
  consultation_date date NOT NULL,
  topic text NOT NULL,
  status text NOT NULL  -- values: booked, held, cancelled
);

-- Announcements (obaveštenja). offering_id set = for students of that course offering; faculty_id set = for a whole faculty; both NULL = for the whole university
CREATE TABLE announcement (
  announcement_id integer PRIMARY KEY,
  offering_id integer REFERENCES course_offering(offering_id),
  faculty_id integer REFERENCES faculty(faculty_id),
  author_teacher_id integer REFERENCES teacher(teacher_id),
  author_staff_id integer REFERENCES staff(staff_id),
  title text NOT NULL,
  body text NOT NULL,
  published_at timestamptz NOT NULL
);

-- Pre-exam points per enrollment (max 70). eligible_for_exam = at least 30 points, the condition for registering the exam
CREATE VIEW v_enrollment_points (
  enrollment_id integer,
  student_id integer,
  offering_id integer,
  course_id integer,
  academic_year_id integer,
  pre_exam_points numeric,
  eligible_for_exam boolean
);

-- Courses passed by exam (položeni ispiti) with final grade (6-10) and ECTS. Recognized exams, internships and theses are in v_student_credit
CREATE VIEW v_passed_course (
  student_id integer,
  course_id integer,
  offering_id integer,
  academic_year_id integer,
  grade smallint,
  total_points numeric(5,2),
  exam_date date,
  ects smallint
);

-- Every completed course of a student with its ECTS: passed exams, recognized exams (priznati ispiti), completed internships (no grade) and defended theses. Sum ects for total ESPB; average grade ignores NULL grades
CREATE VIEW v_student_credit (
  student_id integer,
  course_id integer,
  grade smallint,
  ects smallint,
  completed_on date,
  source text
);

-- Average survey score per course offering and question. Groups with fewer than 5 answers are hidden to protect anonymity
CREATE VIEW v_course_survey_summary (
  survey_id integer,
  offering_id integer,
  question_no smallint,
  question text,
  target text,
  answers bigint,
  average_score numeric
);

-- Total tuition paid per academic year for the dean's own faculty (aggregated, no individual payments)
CREATE VIEW v_faculty_tuition_summary (
  faculty_id integer,
  faculty_name text,
  academic_year text,
  paying_students bigint,
  total_paid_eur numeric
);
