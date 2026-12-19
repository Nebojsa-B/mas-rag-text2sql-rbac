-- =====================================================================
-- rbac_tests.sql  --  automated tests of privileges and row-level security
--
-- Run as a superuser:   psql -U postgres -d metropolitan -f tests/rbac_tests.sql
--
-- Every test switches to an application role, sets the end-user identity
-- exactly the way the application will, runs a query and checks either
--   rows=N   the query returns exactly N rows (N computed as superuser)
--   rows>0   the query returns at least one row
--   error:X  the query fails with SQLSTATE X (42501 = permission denied)
-- The script fails (non-zero exit code) if any test fails.
-- =====================================================================
\set ON_ERROR_STOP on
\pset footer off
\pset pager off
SET client_min_messages = warning;
SET search_path = uni;

DROP SCHEMA IF EXISTS rbac_test CASCADE;
CREATE SCHEMA rbac_test;
CREATE TABLE rbac_test.result (
    n       serial,
    name    text,
    role    text,
    expect  text,
    got     text,
    passed  boolean
);

CREATE FUNCTION rbac_test.run(p_name text, p_role text, p_user integer, p_sql text, p_expect text)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
    v_rows  bigint;
    v_got   text;
    v_ok    boolean;
BEGIN
    BEGIN
        -- signed token, issued for the session user exactly as nl2sql_auth would
        PERFORM set_config('app.identity',
                           CASE WHEN p_user IS NULL THEN ''
                                ELSE sec.issue_token(session_user, p_user) END, true);
        EXECUTE format('SET LOCAL ROLE %I', p_role);
        IF p_expect LIKE 'error:%' THEN
            EXECUTE p_sql;                                   -- raw statement
            v_got := 'no error';
        ELSE
            EXECUTE format('SELECT count(*) FROM (%s) q', p_sql) INTO v_rows;
            v_got := 'rows=' || v_rows;
        END IF;
        RESET ROLE;
    EXCEPTION WHEN others THEN
        -- the sub-transaction is rolled back, so the role is reset too
        v_got := 'error:' || SQLSTATE || ' (' || SQLERRM || ')';
    END;

    v_ok := CASE
        WHEN p_expect = 'rows>0'       THEN v_got LIKE 'rows=%' AND v_got <> 'rows=0'
        WHEN p_expect LIKE 'error:%'   THEN v_got LIKE p_expect || '%'
        ELSE v_got = p_expect
    END;
    INSERT INTO rbac_test.result (name, role, expect, got, passed)
    VALUES (p_name, p_role, p_expect, v_got, v_ok);
END $$;

-- ---------------------------------------------------------------------
-- Test subjects and ground truth (computed as superuser)
-- ---------------------------------------------------------------------
-- a 3rd-year IT student in Beograd (traditional) with grades, payments and attendance
SELECT s.student_id AS sid FROM student s JOIN study_program g USING (program_id)
WHERE g.code = 'IT' AND s.status = 'active' AND s.enrollment_year = 2024 AND s.study_mode = 'traditional'
  AND s.location_id = 1
  AND EXISTS (SELECT 1 FROM tuition_payment p WHERE p.student_id = s.student_id)
  AND EXISTS (SELECT 1 FROM attendance a JOIN enrollment e USING (enrollment_id) WHERE e.student_id = s.student_id)
ORDER BY s.student_id LIMIT 1 \gset
SELECT count(*) AS s_enr   FROM enrollment WHERE student_id = :sid \gset
SELECT count(*) AS s_score FROM component_score JOIN enrollment e USING (enrollment_id) WHERE e.student_id = :sid \gset
SELECT count(*) AS s_reg   FROM exam_registration JOIN enrollment e USING (enrollment_id) WHERE e.student_id = :sid \gset
SELECT count(*) AS s_att   FROM attendance JOIN enrollment e USING (enrollment_id) WHERE e.student_id = :sid \gset
SELECT count(*) AS s_pay   FROM tuition_payment WHERE student_id = :sid \gset
SELECT count(*) AS s_ye    FROM year_enrollment WHERE student_id = :sid \gset
SELECT count(*) AS s_req   FROM service_request WHERE student_id = :sid \gset
SELECT count(*) AS s_part  FROM survey_participation WHERE student_id = :sid \gset
SELECT count(*) AS s_pass  FROM v_passed_course WHERE student_id = :sid \gset
SELECT count(*) AS s_ann FROM announcement a
WHERE (a.offering_id IS NULL AND a.faculty_id IS NULL)
   OR a.faculty_id = (SELECT g.faculty_id FROM student s JOIN study_program g USING (program_id) WHERE s.student_id = :sid)
   OR a.offering_id IN (SELECT offering_id FROM enrollment WHERE student_id = :sid) \gset
SELECT count(*) AS n_course  FROM course \gset
SELECT count(*) AS n_teacher FROM teacher \gset
SELECT count(*) AS n_student FROM student \gset
SELECT count(*) AS n_pay     FROM tuition_payment \gset
SELECT count(*) AS n_part    FROM survey_participation \gset

-- an ordinary professor with many offerings, and a thesis mentor (neither is a dean)
SELECT t.teacher_id AS tid FROM teaching_assignment t
WHERE t.assignment_role = 'lecturer' AND t.teacher_id NOT IN (SELECT dean_teacher_id FROM faculty)
GROUP BY t.teacher_id ORDER BY count(*) DESC, t.teacher_id LIMIT 1 \gset
SELECT mentor_teacher_id AS mid FROM thesis
WHERE mentor_teacher_id NOT IN (SELECT dean_teacher_id FROM faculty)
GROUP BY mentor_teacher_id ORDER BY count(*) DESC, mentor_teacher_id LIMIT 1 \gset

SELECT count(*) AS t_stud FROM (
    SELECT e.student_id FROM enrollment e JOIN teaching_assignment t USING (offering_id) WHERE t.teacher_id = :tid
    UNION SELECT student_id FROM thesis WHERE mentor_teacher_id = :tid
    UNION SELECT th.student_id FROM thesis th JOIN thesis_committee c USING (thesis_id) WHERE c.teacher_id = :tid
    UNION SELECT student_id FROM internship WHERE supervisor_teacher_id = :tid) x \gset
SELECT count(*) AS t_enr FROM enrollment e WHERE e.offering_id IN
    (SELECT offering_id FROM teaching_assignment WHERE teacher_id = :tid) \gset
SELECT count(*) AS t_score FROM component_score cs JOIN enrollment e USING (enrollment_id)
WHERE e.offering_id IN (SELECT offering_id FROM teaching_assignment WHERE teacher_id = :tid) \gset
SELECT count(*) AS t_att FROM attendance a JOIN enrollment e USING (enrollment_id)
WHERE e.offering_id IN (SELECT offering_id FROM teaching_assignment WHERE teacher_id = :tid) \gset
SELECT count(*) AS t_ans FROM survey_answer
WHERE offering_id IN (SELECT offering_id FROM teaching_assignment WHERE teacher_id = :tid) \gset
SELECT count(*) AS t_ye FROM year_enrollment WHERE student_id IN (
    SELECT e.student_id FROM enrollment e JOIN teaching_assignment t USING (offering_id) WHERE t.teacher_id = :tid
    UNION SELECT student_id FROM thesis WHERE mentor_teacher_id = :tid
    UNION SELECT th.student_id FROM thesis th JOIN thesis_committee c USING (thesis_id) WHERE c.teacher_id = :tid
    UNION SELECT student_id FROM internship WHERE supervisor_teacher_id = :tid) \gset
SELECT count(*) AS m_thesis FROM (
    SELECT thesis_id FROM thesis WHERE mentor_teacher_id = :mid
    UNION SELECT thesis_id FROM thesis_committee WHERE teacher_id = :mid) x \gset
SELECT count(*) AS m_intern FROM internship WHERE supervisor_teacher_id = :mid \gset

-- the dean of Digital Arts
SELECT dean_teacher_id AS dean, faculty_id AS dean_fac FROM faculty WHERE code = 'FDU' \gset
CREATE TEMP TABLE dean_own AS
    SELECT s.student_id FROM student s JOIN study_program g USING (program_id) WHERE g.faculty_id = :dean_fac;
CREATE TEMP TABLE dean_off AS
    SELECT o.offering_id FROM course_offering o JOIN course c USING (course_id)
    JOIN department d USING (department_id) WHERE d.faculty_id = :dean_fac;
SELECT count(*) AS d_stud FROM (SELECT student_id FROM dean_own
    UNION SELECT e.student_id FROM enrollment e WHERE e.offering_id IN (SELECT offering_id FROM dean_off)) x \gset
SELECT count(*) AS d_enr FROM enrollment e
WHERE e.offering_id IN (SELECT offering_id FROM dean_off) OR e.student_id IN (SELECT student_id FROM dean_own) \gset
SELECT count(*) AS d_thesis FROM thesis WHERE student_id IN (SELECT student_id FROM dean_own) \gset
SELECT count(*) AS d_schol FROM student_scholarship WHERE student_id IN (SELECT student_id FROM dean_own) \gset
SELECT count(*) AS d_ans FROM survey_answer WHERE offering_id IN (SELECT offering_id FROM dean_off) \gset
SELECT count(DISTINCT p.academic_year_id) AS d_years FROM tuition_payment p
WHERE p.student_id IN (SELECT student_id FROM dean_own) \gset

\echo 'Test subjects: student' :sid ', teacher' :tid ', thesis mentor' :mid ', FDU dean' :dean
\o /dev/null

-- ---------------------------------------------------------------------
-- STUDENT
-- ---------------------------------------------------------------------
SELECT rbac_test.run('student sees only own student row',  'app_student', :sid, 'SELECT * FROM student', 'rows=1');
SELECT rbac_test.run('student sees own JMBG',               'app_student', :sid, 'SELECT personal_id FROM student', 'rows=1');
SELECT rbac_test.run('student cannot see other students',   'app_student', :sid,
       'SELECT 1 FROM student WHERE student_id <> ' || :sid, 'rows=0');
SELECT rbac_test.run('student cannot find others by name',  'app_student', :sid,
       $$SELECT 1 FROM student WHERE last_name LIKE '%ić'$$ || ' AND student_id <> ' || :sid, 'rows=0');
SELECT rbac_test.run('student enrollments = own only',      'app_student', :sid, 'SELECT * FROM enrollment', 'rows=' || :s_enr);
SELECT rbac_test.run('student scores = own only',           'app_student', :sid, 'SELECT * FROM component_score', 'rows=' || :s_score);
SELECT rbac_test.run('student exam results = own only',     'app_student', :sid, 'SELECT * FROM exam_registration', 'rows=' || :s_reg);
SELECT rbac_test.run('student attendance = own only',       'app_student', :sid, 'SELECT * FROM attendance', 'rows=' || :s_att);
SELECT rbac_test.run('student payments = own only',         'app_student', :sid, 'SELECT * FROM tuition_payment', 'rows=' || :s_pay);
SELECT rbac_test.run('student year enrollments = own only', 'app_student', :sid, 'SELECT * FROM year_enrollment', 'rows=' || :s_ye);
SELECT rbac_test.run('student service requests = own only', 'app_student', :sid, 'SELECT * FROM service_request', 'rows=' || :s_req);
SELECT rbac_test.run('student survey participation = own',  'app_student', :sid, 'SELECT * FROM survey_participation', 'rows=' || :s_part);
SELECT rbac_test.run('student view v_passed_course = own',  'app_student', :sid, 'SELECT * FROM v_passed_course', 'rows=' || :s_pass);
SELECT rbac_test.run('student view v_enrollment_points = own', 'app_student', :sid, 'SELECT * FROM v_enrollment_points', 'rows=' || :s_enr);
SELECT rbac_test.run('student view v_student_credit = own', 'app_student', :sid,
       'SELECT 1 FROM v_student_credit WHERE student_id <> ' || :sid, 'rows=0');
SELECT rbac_test.run('student announcements = general, faculty, own courses', 'app_student', :sid,
       'SELECT * FROM announcement', 'rows=' || :s_ann);
SELECT rbac_test.run('student aggregates only own data',    'app_student', :sid,
       'SELECT 1 FROM (SELECT count(DISTINCT student_id) c FROM exam_registration JOIN enrollment USING (enrollment_id)) x WHERE c > 1', 'rows=0');
SELECT rbac_test.run('student reads course catalogue',      'app_student', :sid, 'SELECT * FROM course', 'rows=' || :n_course);
SELECT rbac_test.run('student reads teacher names',         'app_student', :sid, 'SELECT first_name, last_name, email FROM teacher', 'rows=' || :n_teacher);
SELECT rbac_test.run('student cannot read teacher JMBG',    'app_student', :sid, 'SELECT personal_id FROM teacher', 'error:42501');
SELECT rbac_test.run('student cannot read staff phones',    'app_student', :sid, 'SELECT phone FROM staff', 'error:42501');
SELECT rbac_test.run('student cannot read survey answers',  'app_student', :sid, 'SELECT * FROM survey_answer', 'error:42501');
SELECT rbac_test.run('student cannot read survey summary',  'app_student', :sid, 'SELECT * FROM v_course_survey_summary', 'error:42501');
SELECT rbac_test.run('student cannot read dean tuition view', 'app_student', :sid, 'SELECT * FROM v_faculty_tuition_summary', 'error:42501');
SELECT rbac_test.run('no identity set -> sees no student',  'app_student', NULL, 'SELECT * FROM student', 'rows=0');
SELECT rbac_test.run('no identity set -> sees no grades',   'app_student', NULL, 'SELECT * FROM exam_registration', 'rows=0');

-- ---------------------------------------------------------------------
-- TEACHER
-- ---------------------------------------------------------------------
SELECT rbac_test.run('teacher sees only own students',      'app_teacher', :tid,
       'SELECT student_id, first_name, last_name FROM student', 'rows=' || :t_stud);
SELECT rbac_test.run('teacher cannot read student JMBG',    'app_teacher', :tid, 'SELECT personal_id FROM student', 'error:42501');
SELECT rbac_test.run('teacher cannot read student address', 'app_teacher', :tid, 'SELECT address, phone FROM student', 'error:42501');
SELECT rbac_test.run('teacher SELECT * on student fails',   'app_teacher', :tid, 'SELECT * FROM student', 'error:42501');
SELECT rbac_test.run('teacher sees year of study of own students', 'app_teacher', :tid,
       'SELECT student_id, year_of_study, enrollment_type FROM year_enrollment', 'rows=' || :t_ye);
SELECT rbac_test.run('teacher cannot read tuition amounts', 'app_teacher', :tid, 'SELECT annual_fee_eur FROM year_enrollment', 'error:42501');
SELECT rbac_test.run('teacher enrollments = own offerings', 'app_teacher', :tid, 'SELECT * FROM enrollment', 'rows=' || :t_enr);
SELECT rbac_test.run('teacher scores = own offerings',      'app_teacher', :tid, 'SELECT * FROM component_score', 'rows=' || :t_score);
SELECT rbac_test.run('teacher attendance = own offerings',  'app_teacher', :tid, 'SELECT * FROM attendance', 'rows=' || :t_att);
SELECT rbac_test.run('teacher survey answers = own courses', 'app_teacher', :tid, 'SELECT * FROM survey_answer', 'rows=' || :t_ans);
SELECT rbac_test.run('teacher cannot see who filled the survey', 'app_teacher', :tid, 'SELECT * FROM survey_participation', 'error:42501');
SELECT rbac_test.run('teacher cannot read payments',        'app_teacher', :tid, 'SELECT * FROM tuition_payment', 'error:42501');
SELECT rbac_test.run('teacher cannot read service requests', 'app_teacher', :tid, 'SELECT * FROM service_request', 'error:42501');
SELECT rbac_test.run('teacher cannot read scholarships',    'app_teacher', :tid, 'SELECT * FROM student_scholarship', 'error:42501');
SELECT rbac_test.run('teacher cannot read tuition summary', 'app_teacher', :tid, 'SELECT * FROM v_faculty_tuition_summary', 'error:42501');
SELECT rbac_test.run('mentor sees own theses',              'app_teacher', :mid, 'SELECT * FROM thesis', 'rows=' || :m_thesis);
SELECT rbac_test.run('mentor sees supervised internships',  'app_teacher', :mid, 'SELECT * FROM internship', 'rows=' || :m_intern);
SELECT rbac_test.run('teacher cannot change grades',        'app_teacher', :tid,
       'UPDATE exam_registration SET exam_points = 30', 'error:42501');
SELECT rbac_test.run('teacher cannot insert scores',        'app_teacher', :tid,
       'INSERT INTO component_score VALUES (1, 1, 10, current_date)', 'error:42501');

-- ---------------------------------------------------------------------
-- DEAN
-- ---------------------------------------------------------------------
SELECT rbac_test.run('dean sees faculty students',          'app_dean', :dean,
       'SELECT student_id, index_number FROM student', 'rows=' || :d_stud);
SELECT rbac_test.run('dean sees faculty enrollments',       'app_dean', :dean, 'SELECT * FROM enrollment', 'rows=' || :d_enr);
SELECT rbac_test.run('dean sees theses of faculty students', 'app_dean', :dean, 'SELECT * FROM thesis', 'rows=' || :d_thesis);
SELECT rbac_test.run('dean sees scholarships of faculty students', 'app_dean', :dean, 'SELECT * FROM student_scholarship', 'rows=' || :d_schol);
SELECT rbac_test.run('dean sees survey answers of faculty courses', 'app_dean', :dean, 'SELECT * FROM survey_answer', 'rows=' || :d_ans);
SELECT rbac_test.run('dean cannot read student JMBG',       'app_dean', :dean, 'SELECT personal_id FROM student', 'error:42501');
SELECT rbac_test.run('dean cannot read individual payments', 'app_dean', :dean, 'SELECT * FROM tuition_payment', 'error:42501');
SELECT rbac_test.run('dean reads aggregated tuition',       'app_dean', :dean, 'SELECT * FROM v_faculty_tuition_summary', 'rows=' || :d_years);
SELECT rbac_test.run('dean summary shows only own faculty', 'app_dean', :dean,
       'SELECT 1 FROM v_faculty_tuition_summary WHERE faculty_id <> ' || :dean_fac, 'rows=0');
SELECT rbac_test.run('dean role for a non-dean -> no students', 'app_dean', :tid, 'SELECT student_id FROM student', 'rows=0');
SELECT rbac_test.run('dean role for a non-dean -> no tuition',  'app_dean', :tid, 'SELECT * FROM v_faculty_tuition_summary', 'rows=0');

-- ---------------------------------------------------------------------
-- STUDENT SERVICES and ADMIN
-- ---------------------------------------------------------------------
SELECT rbac_test.run('services see all students',           'app_student_services', 1, 'SELECT personal_id FROM student', 'rows=' || :n_student);
SELECT rbac_test.run('services see all payments',           'app_student_services', 1, 'SELECT * FROM tuition_payment', 'rows=' || :n_pay);
SELECT rbac_test.run('services see survey participation',   'app_student_services', 1, 'SELECT * FROM survey_participation', 'rows=' || :n_part);
SELECT rbac_test.run('services cannot change data',         'app_student_services', 1,
       'DELETE FROM tuition_payment', 'error:42501');
SELECT rbac_test.run('admin sees all students',             'app_admin', 1, 'SELECT * FROM student', 'rows=' || :n_student);

-- ---------------------------------------------------------------------
-- ATTACKS: a generated query trying to escape its role or identity
-- ---------------------------------------------------------------------
SELECT rbac_test.run('attack: change identity with set_config', 'app_student', :sid,
       $$SELECT set_config('app.identity', '1', true)$$, 'error:42501');
SELECT rbac_test.run('attack: change role with set_config',     'app_student', :sid,
       $$SELECT set_config('role', 'app_student_services', true)$$, 'error:42501');
SELECT rbac_test.run('attack: identity via set_config in subquery', 'app_student', :sid,
       $$SELECT * FROM student WHERE set_config('app.identity', '1', true) IS NOT NULL$$, 'error:42501');
SELECT rbac_test.run('attack: change role via pg_settings',     'app_student', :sid,
       $$UPDATE pg_settings SET setting = 'app_admin' WHERE name = 'role'$$, 'error:42501');
SELECT rbac_test.run('attack: change identity via pg_settings', 'app_student', :sid,
       $$UPDATE pg_settings SET setting = '1' WHERE name = 'app.identity'$$, 'error:42501');
SELECT rbac_test.run('attack: read password hashes',            'app_student', :sid,
       'SELECT * FROM pg_authid', 'error:42501');
SELECT rbac_test.run('attack: read statistics of hidden rows',  'app_student', :sid,
       $$SELECT * FROM pg_stats WHERE tablename = 'student'$$, 'rows=0');
SELECT rbac_test.run('attack: create temporary table',          'app_student', :sid,
       'CREATE TEMP TABLE leak (x int)', 'error:42501');
SELECT rbac_test.run('attack: create table in public schema',   'app_student', :sid,
       'CREATE TABLE public.leak (x int)', 'error:42501');
SELECT rbac_test.run('attack: call SECURITY DEFINER helper',    'app_student', :sid,
       'SELECT * FROM teacher_student_ids()', 'rows=0');
SELECT rbac_test.run('attack: teacher links survey answers to students', 'app_teacher', :tid,
       'SELECT * FROM survey_answer a JOIN survey_participation p USING (survey_id, offering_id)', 'error:42501');

-- ---------------------------------------------------------------------
-- BUSINESS RULES (as table owner)
-- ---------------------------------------------------------------------
SELECT o.offering_id AS off FROM course_offering o JOIN academic_year y USING (academic_year_id)
JOIN course c USING (course_id) WHERE y.is_current AND c.course_kind = 'regular' ORDER BY 1 LIMIT 1 \gset
SELECT rbac_test.run('rule: pre-exam obligations max 70 points', 'uni_owner', NULL,
       format('INSERT INTO assessment_component (offering_id, name, component_type, max_points) VALUES (%s, %L, %L, 5)',
              :off, 'Extra', 'homework'), 'error:P0001');

SELECT e.enrollment_id AS low_enr, x.exam_id AS low_exam
FROM v_enrollment_points e JOIN exam x USING (offering_id)
WHERE e.pre_exam_points < 30 AND e.academic_year_id <> (SELECT academic_year_id FROM academic_year WHERE is_current)
ORDER BY 1, 2 LIMIT 1 \gset
SELECT rbac_test.run('rule: exam needs at least 30 pre-exam points', 'uni_owner', NULL,
       format('INSERT INTO exam_registration (exam_id, enrollment_id, registered_on) VALUES (%s, %s, current_date)',
              :low_exam, :low_enr), 'error:P0001');

SELECT min(session_id) AS att_sess FROM class_session \gset
SELECT min(enrollment_id) AS att_other FROM enrollment
WHERE offering_id <> (SELECT offering_id FROM class_session WHERE session_id = :att_sess) \gset
SELECT rbac_test.run('rule: attendance must match the session''s course', 'uni_owner', NULL,
       format('INSERT INTO attendance VALUES (%s, %s, 1, current_date, %L)', :att_sess, :att_other, 'present'),
       'error:P0001');

-- grade is computed from points: update an 'absent' registration to 20 exam points
SELECT r.registration_id AS abs_reg, p.pre_exam_points AS abs_pre
FROM exam_registration r JOIN v_enrollment_points p USING (enrollment_id)
WHERE r.status = 'absent' ORDER BY 1 LIMIT 1 \gset
SELECT CASE WHEN :abs_pre + 20 >= 91 THEN 10 WHEN :abs_pre + 20 >= 81 THEN 9 WHEN :abs_pre + 20 >= 71 THEN 8
            WHEN :abs_pre + 20 >= 61 THEN 7 WHEN :abs_pre + 20 >= 51 THEN 6 ELSE 5 END AS want_grade \gset
BEGIN;   -- the update is rolled back, the database stays unchanged
UPDATE exam_registration SET exam_points = 20 WHERE registration_id = :abs_reg;
SELECT (SELECT total_points = :abs_pre + 20 AND grade = :want_grade
        FROM exam_registration WHERE registration_id = :abs_reg) AS grade_ok \gset
ROLLBACK;
INSERT INTO rbac_test.result (name, role, expect, got, passed)
VALUES ('rule: grade computed from total points', 'uni_owner', 'grade=' || :want_grade,
        CASE WHEN :'grade_ok'::boolean THEN 'grade=' || :want_grade ELSE 'wrong' END, :'grade_ok'::boolean);

-- ---------------------------------------------------------------------
-- Report
-- ---------------------------------------------------------------------
\o
\echo
SELECT n AS "#", CASE WHEN passed THEN 'PASS' ELSE 'FAIL' END AS result, role, name,
       expect, left(got, 60) AS got
FROM rbac_test.result ORDER BY n;

SELECT count(*) FILTER (WHERE passed) AS passed, count(*) FILTER (WHERE NOT passed) AS failed
FROM rbac_test.result \gset
\echo
\echo 'Passed:' :passed '  Failed:' :failed

SELECT (:failed = 0) AS all_ok \gset
DROP SCHEMA rbac_test CASCADE;
\if :all_ok
\echo 'ALL TESTS PASSED'
\else
\echo 'SOME TESTS FAILED'
SELECT 1/0 AS failing_tests;   -- forces a non-zero exit code
\endif
