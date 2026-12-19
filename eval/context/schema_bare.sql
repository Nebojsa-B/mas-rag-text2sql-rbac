-- PostgreSQL schema "uni": information system of Univerzitet Metropolitan
-- (campuses in Belgrade and Niš). Text values in data are in Serbian.

CREATE TABLE location (
  location_id integer PRIMARY KEY,
  city text NOT NULL,
  address text NOT NULL,
  postal_code text NOT NULL,
  phone text NOT NULL,
  UNIQUE(city)
);

CREATE TABLE faculty (
  faculty_id integer PRIMARY KEY,
  code text NOT NULL,
  name text NOT NULL,
  name_en text NOT NULL,
  dean_teacher_id integer REFERENCES teacher(teacher_id),
  UNIQUE(code)
);

CREATE TABLE department (
  department_id integer PRIMARY KEY,
  faculty_id integer REFERENCES faculty(faculty_id) NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  head_teacher_id integer REFERENCES teacher(teacher_id),
  UNIQUE(code)
);

CREATE TABLE study_program (
  program_id integer PRIMARY KEY,
  faculty_id integer REFERENCES faculty(faculty_id) NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  name_en text NOT NULL,
  level text NOT NULL,  -- values: bachelor, master
  ects_total smallint NOT NULL,
  duration_years smallint NOT NULL,
  degree_title text NOT NULL,
  UNIQUE(code)
);

CREATE TABLE program_module (
  module_id integer PRIMARY KEY,
  program_id integer REFERENCES study_program(program_id) NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  name_en text NOT NULL,
  from_year smallint NOT NULL,
  UNIQUE(code)
);

CREATE TABLE academic_year (
  academic_year_id integer PRIMARY KEY,
  label text NOT NULL,
  start_date date NOT NULL,
  end_date date NOT NULL,
  is_current boolean NOT NULL,
  UNIQUE(label)
);

CREATE TABLE tuition_fee (
  program_id integer REFERENCES study_program(program_id) NOT NULL,
  location_id integer REFERENCES location(location_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  annual_fee_eur numeric(8,2) NOT NULL,
  PRIMARY KEY (program_id, location_id, academic_year_id)
);

CREATE TABLE course (
  course_id integer PRIMARY KEY,
  code text NOT NULL,
  name text NOT NULL,
  name_en text NOT NULL,
  ects smallint NOT NULL,
  hours_lecture smallint NOT NULL,
  hours_exercise smallint NOT NULL,
  course_kind text NOT NULL,  -- values: regular, internship, thesis
  department_id integer REFERENCES department(department_id) NOT NULL,
  UNIQUE(code)
);

CREATE TABLE elective_group (
  elective_group_id integer PRIMARY KEY,
  program_id integer REFERENCES study_program(program_id) NOT NULL,
  module_id integer REFERENCES program_module(module_id),
  code text NOT NULL,
  year_of_study smallint NOT NULL,
  semester text NOT NULL,  -- values: fall, spring
  choose_count smallint NOT NULL
);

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

CREATE TABLE course_prerequisite (
  course_id integer REFERENCES course(course_id) NOT NULL,
  required_course_id integer REFERENCES course(course_id) NOT NULL,
  PRIMARY KEY (course_id, required_course_id)
);

CREATE TABLE teacher (
  teacher_id integer PRIMARY KEY,
  first_name text NOT NULL,
  last_name text NOT NULL,
  title text NOT NULL,  -- values: teaching_assistant, assistant_professor, associate_professor, full_professor
  department_id integer REFERENCES department(department_id) NOT NULL,
  location_id integer REFERENCES location(location_id) NOT NULL,
  email text NOT NULL,
  phone text,
  personal_id character(13) NOT NULL,
  hire_date date NOT NULL,
  UNIQUE(email),
  UNIQUE(personal_id)
);

CREATE TABLE staff (
  staff_id integer PRIMARY KEY,
  first_name text NOT NULL,
  last_name text NOT NULL,
  unit text NOT NULL,  -- values: student_services, finance, it_services, career_center, quality_office
  location_id integer REFERENCES location(location_id) NOT NULL,
  email text NOT NULL,
  phone text,
  UNIQUE(email)
);

CREATE TABLE room (
  room_id integer PRIMARY KEY,
  location_id integer REFERENCES location(location_id) NOT NULL,
  code text NOT NULL,
  name text NOT NULL,
  room_type text NOT NULL,  -- values: amphitheater, classroom, computer_lab, design_studio
  capacity smallint NOT NULL,
  UNIQUE(location_id, code)
);

CREATE TABLE student (
  student_id integer PRIMARY KEY,
  index_number text NOT NULL,
  first_name text NOT NULL,
  last_name text NOT NULL,
  personal_id character(13) NOT NULL,
  date_of_birth date NOT NULL,
  gender character(1) NOT NULL,  -- values: M, F
  email text NOT NULL,
  phone text,
  address text,
  city text,
  program_id integer REFERENCES study_program(program_id) NOT NULL,
  module_id integer REFERENCES program_module(module_id),
  enrollment_year smallint NOT NULL,
  year_of_study smallint NOT NULL,
  study_mode text NOT NULL,  -- values: traditional, online
  location_id integer REFERENCES location(location_id) NOT NULL,
  status text NOT NULL,  -- values: active, graduated, dropped_out
  graduation_date date,
  UNIQUE(index_number),
  UNIQUE(personal_id),
  UNIQUE(email)
);

CREATE TABLE year_enrollment (
  year_enrollment_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  year_of_study smallint NOT NULL,
  enrollment_type text NOT NULL,  -- values: first_time, next_year, repeat_year, thesis_extension
  study_mode text NOT NULL,  -- values: traditional, online
  location_id integer REFERENCES location(location_id) NOT NULL,
  payment_plan text NOT NULL,  -- values: annual, installments
  annual_fee_eur numeric(8,2) NOT NULL,
  enrolled_on date NOT NULL,
  UNIQUE(student_id, academic_year_id)
);

CREATE TABLE scholarship_type (
  scholarship_type_id integer PRIMARY KEY,
  code text NOT NULL,
  name text NOT NULL,
  description text NOT NULL,
  discount_percent smallint NOT NULL,
  UNIQUE(code)
);

CREATE TABLE student_scholarship (
  student_id integer REFERENCES student(student_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  scholarship_type_id integer REFERENCES scholarship_type(scholarship_type_id) NOT NULL,
  awarded_on date NOT NULL,
  PRIMARY KEY (student_id, academic_year_id)
);

CREATE TABLE tuition_payment (
  payment_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  installment text NOT NULL,  -- values: annual, advance, installment_1, installment_2, installment_3
  amount_eur numeric(8,2) NOT NULL,
  due_date date NOT NULL,
  paid_on date NOT NULL,
  method text NOT NULL,  -- values: bank_transfer, card, cash
  UNIQUE(student_id, academic_year_id, installment)
);

CREATE TABLE fee_item (
  fee_item_id integer PRIMARY KEY,
  code text NOT NULL,
  name text NOT NULL,
  amount numeric(10,2) NOT NULL,
  currency text NOT NULL,  -- values: RSD, EUR
  UNIQUE(code)
);

CREATE TABLE service_request (
  request_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  fee_item_id integer REFERENCES fee_item(fee_item_id) NOT NULL,
  requested_on date NOT NULL,
  status text NOT NULL,  -- values: submitted, in_progress, completed, rejected
  processed_by integer REFERENCES staff(staff_id),
  completed_on date
);

CREATE TABLE course_offering (
  offering_id integer PRIMARY KEY,
  course_id integer REFERENCES course(course_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  semester text NOT NULL,  -- values: fall, spring
  location_id integer REFERENCES location(location_id) NOT NULL,
  UNIQUE(course_id, academic_year_id, semester, location_id)
);

CREATE TABLE teaching_assignment (
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,
  assignment_role text NOT NULL,  -- values: lecturer, assistant
  PRIMARY KEY (offering_id, teacher_id)
);

CREATE TABLE class_session (
  session_id integer PRIMARY KEY,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  session_type text NOT NULL,  -- values: lecture, exercise
  teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,
  weekday smallint NOT NULL,
  start_time time without time zone NOT NULL,
  end_time time without time zone NOT NULL,
  room_id integer REFERENCES room(room_id) NOT NULL
);

CREATE TABLE enrollment (
  enrollment_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  enrolled_on date NOT NULL,
  is_carried_over boolean NOT NULL,
  UNIQUE(student_id, offering_id)
);

CREATE TABLE attendance (
  session_id integer REFERENCES class_session(session_id) NOT NULL,
  enrollment_id integer REFERENCES enrollment(enrollment_id) NOT NULL,
  week_no smallint NOT NULL,
  class_date date NOT NULL,
  status text NOT NULL,  -- values: present, absent, excused
  PRIMARY KEY (session_id, enrollment_id, week_no)
);

CREATE TABLE assessment_component (
  component_id integer PRIMARY KEY,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  name text NOT NULL,
  component_type text NOT NULL,  -- values: project, seminar_paper, homework, test, activity, lab
  max_points numeric(5,2) NOT NULL
);

CREATE TABLE component_score (
  component_id integer REFERENCES assessment_component(component_id) NOT NULL,
  enrollment_id integer REFERENCES enrollment(enrollment_id) NOT NULL,
  points numeric(5,2) NOT NULL,
  graded_on date NOT NULL,
  PRIMARY KEY (component_id, enrollment_id)
);

CREATE TABLE exam_period (
  exam_period_id integer PRIMARY KEY,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  name text NOT NULL,  -- values: November, December, January, June, September, October
  is_regular boolean NOT NULL,
  start_date date NOT NULL,
  end_date date NOT NULL,
  UNIQUE(academic_year_id, name)
);

CREATE TABLE exam (
  exam_id integer PRIMARY KEY,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  exam_period_id integer REFERENCES exam_period(exam_period_id) NOT NULL,
  term character(1) NOT NULL,  -- values: A, B
  exam_date date NOT NULL,
  start_time time without time zone NOT NULL,
  room_id integer REFERENCES room(room_id) NOT NULL,
  UNIQUE(offering_id, exam_period_id, term)
);

CREATE TABLE exam_registration (
  registration_id integer PRIMARY KEY,
  exam_id integer REFERENCES exam(exam_id) NOT NULL,
  enrollment_id integer REFERENCES enrollment(enrollment_id) NOT NULL,
  registered_on date NOT NULL,
  late_registration boolean NOT NULL,
  status text NOT NULL,  -- values: registered, absent, passed, failed
  exam_points numeric(4,2),
  total_points numeric(5,2),
  grade smallint,
  UNIQUE(exam_id, enrollment_id)
);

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

CREATE TABLE company (
  company_id integer PRIMARY KEY,
  name text NOT NULL,
  city text NOT NULL,
  industry text NOT NULL,
  UNIQUE(name)
);

CREATE TABLE internship (
  internship_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  course_id integer REFERENCES course(course_id) NOT NULL,
  company_id integer REFERENCES company(company_id) NOT NULL,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  supervisor_teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,
  company_mentor text NOT NULL,
  start_date date NOT NULL,
  end_date date NOT NULL,
  hours smallint NOT NULL,
  status text NOT NULL  -- values: planned, in_progress, completed
);

CREATE TABLE thesis (
  thesis_id integer PRIMARY KEY,
  student_id integer REFERENCES student(student_id) NOT NULL,
  course_id integer REFERENCES course(course_id) NOT NULL,
  title text NOT NULL,
  mentor_teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,
  status text NOT NULL,  -- values: topic_submitted, topic_approved, submitted, defended
  topic_submitted_on date NOT NULL,
  topic_approved_on date,
  submitted_on date,
  defense_date date,
  grade smallint
);

CREATE TABLE thesis_committee (
  thesis_id integer REFERENCES thesis(thesis_id) NOT NULL,
  teacher_id integer REFERENCES teacher(teacher_id) NOT NULL,
  committee_role text NOT NULL,  -- values: chair, member, mentor
  PRIMARY KEY (thesis_id, teacher_id)
);

CREATE TABLE survey (
  survey_id integer PRIMARY KEY,
  academic_year_id integer REFERENCES academic_year(academic_year_id) NOT NULL,
  semester text NOT NULL,  -- values: fall, spring
  opens_on date NOT NULL,
  closes_on date NOT NULL,
  UNIQUE(academic_year_id, semester)
);

CREATE TABLE survey_question (
  question_id integer PRIMARY KEY,
  question_no smallint NOT NULL,
  text text NOT NULL,
  target text NOT NULL,  -- values: course, lecturer, assistant
  UNIQUE(question_no)
);

CREATE TABLE survey_answer (
  answer_id integer PRIMARY KEY,
  survey_id integer REFERENCES survey(survey_id) NOT NULL,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  question_id integer REFERENCES survey_question(question_id) NOT NULL,
  score smallint NOT NULL
);

CREATE TABLE survey_participation (
  survey_id integer REFERENCES survey(survey_id) NOT NULL,
  student_id integer REFERENCES student(student_id) NOT NULL,
  offering_id integer REFERENCES course_offering(offering_id) NOT NULL,
  submitted_on date NOT NULL,
  PRIMARY KEY (survey_id, student_id, offering_id)
);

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

CREATE TABLE consultation_booking (
  booking_id integer PRIMARY KEY,
  slot_id integer REFERENCES consultation_slot(slot_id) NOT NULL,
  student_id integer REFERENCES student(student_id) NOT NULL,
  consultation_date date NOT NULL,
  topic text NOT NULL,
  status text NOT NULL  -- values: booked, held, cancelled
);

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

CREATE VIEW v_enrollment_points (
  enrollment_id integer,
  student_id integer,
  offering_id integer,
  course_id integer,
  academic_year_id integer,
  pre_exam_points numeric,
  eligible_for_exam boolean
);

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

CREATE VIEW v_student_credit (
  student_id integer,
  course_id integer,
  grade smallint,
  ects smallint,
  completed_on date,
  source text
);

CREATE VIEW v_course_survey_summary (
  survey_id integer,
  offering_id integer,
  question_no smallint,
  question text,
  target text,
  answers bigint,
  average_score numeric
);

CREATE VIEW v_faculty_tuition_summary (
  faculty_id integer,
  faculty_name text,
  academic_year text,
  paying_students bigint,
  total_paid_eur numeric
);
