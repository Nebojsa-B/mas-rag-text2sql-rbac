-- =====================================================================
-- 04_security.sql  --  privileges and row-level security (RLS)
--
-- Access is controlled on three levels:
--   table level   GRANT SELECT ON table             (e.g. tuition_payment)
--   column level  GRANT SELECT (col, ...) ON table  (e.g. student.personal_id)
--   row level     CREATE POLICY ... USING (...)     (e.g. only my own grades)
--
-- The identity of the end user is passed by the application per
-- transaction as a SIGNED token:   SET LOCAL app.identity = '<token>';
--   student                      -> student_id
--   teacher, dean                -> teacher_id
--   student services, admin      -> staff_id (they see all rows anyway)
--
-- Why signed?  Any session may SET a custom setting such as app.identity;
-- PostgreSQL has no privilege that forbids it.  If the setting held a plain
-- id, a generated "SET LOCAL app.identity = '1'; SELECT ..." would let a
-- student become student 1.  The token therefore carries an HMAC made with
-- a key that only uni_owner can read:
--     token = <user_id>.<expires_unix>.<hmac_sha256(login:user_id:expires, key)>
-- It is issued by sec.issue_token() (login nl2sql_auth = the authentication
-- step of the application) and checked by app_user_id() on every query.
-- A forged, altered, expired or foreign-login token raises SQLSTATE 28000.
--
-- All nl2sql_* roles are read-only: the natural-language interface is for
-- asking questions, never for changing data.
-- =====================================================================

SET search_path = uni;

-- ---------------------------------------------------------------------
-- Signing key and token issuing (schema sec, invisible to app roles)
-- ---------------------------------------------------------------------
CREATE SCHEMA sec AUTHORIZATION uni_owner;
REVOKE ALL ON SCHEMA sec FROM PUBLIC;
CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA sec;

SET ROLE uni_owner;

CREATE TABLE sec.signing_key (
    one  boolean PRIMARY KEY DEFAULT true CHECK (one),
    key  bytea   NOT NULL
);
COMMENT ON TABLE sec.signing_key IS 'Random HMAC key for identity tokens, generated at database creation';
INSERT INTO sec.signing_key (key) VALUES (sec.gen_random_bytes(32));

CREATE FUNCTION sec.sign(p_payload text) RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = sec, pg_temp AS $$
    SELECT encode(hmac(convert_to(p_payload, 'UTF8'), (SELECT key FROM signing_key), 'sha256'), 'hex')
$$;

CREATE FUNCTION sec.issue_token(p_login name, p_user_id integer, p_ttl interval DEFAULT '8 hours')
RETURNS text LANGUAGE sql VOLATILE SECURITY DEFINER SET search_path = sec, pg_temp AS $$
    SELECT p_user_id || '.' || e || '.' || sign(p_login || ':' || p_user_id || ':' || e)
    FROM (SELECT floor(extract(epoch FROM now() + p_ttl))::bigint AS e) x
$$;
COMMENT ON FUNCTION sec.issue_token(name, integer, interval) IS
    'Signed identity token for the given login role and user id (student_id, teacher_id or staff_id)';

-- ---------------------------------------------------------------------
-- Identity helper functions
-- SECURITY DEFINER: they run as uni_owner (table owner, not subject to RLS),
-- which avoids policies recursively triggering other policies.
-- Policies call app_user_id() as (SELECT app_user_id()) so the token is
-- verified once per query instead of once per row.
-- ---------------------------------------------------------------------

CREATE FUNCTION app_user_id() RETURNS integer
LANGUAGE plpgsql STABLE SECURITY DEFINER SET search_path = uni, pg_temp AS $$
DECLARE
    v_token text := nullif(current_setting('app.identity', true), '');
    v_part  text[];
BEGIN
    IF v_token IS NULL THEN
        RETURN NULL;                                  -- no identity: sees no rows
    END IF;
    v_part := string_to_array(v_token, '.');
    IF coalesce(array_length(v_part, 1), 0) <> 3
       OR v_part[1] !~ '^[0-9]{1,9}$' OR v_part[2] !~ '^[0-9]{1,12}$'
       OR v_part[3] IS DISTINCT FROM sec.sign(session_user || ':' || v_part[1] || ':' || v_part[2]) THEN
        RAISE EXCEPTION 'invalid identity token' USING ERRCODE = '28000';
    END IF;
    IF v_part[2]::bigint < extract(epoch FROM now()) THEN
        RAISE EXCEPTION 'identity token expired' USING ERRCODE = '28000';
    END IF;
    RETURN v_part[1]::integer;
END $$;
COMMENT ON FUNCTION app_user_id() IS 'Id of the logged-in end user (student_id, teacher_id or staff_id, depending on the role), taken from the verified token in app.identity';

-- offerings the teacher teaches (as lecturer or assistant)
CREATE FUNCTION teacher_offering_ids() RETURNS SETOF integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = uni, pg_temp AS $$
    SELECT offering_id FROM teaching_assignment WHERE teacher_id = (SELECT app_user_id())
$$;

-- theses where the teacher is the mentor or a committee member
CREATE FUNCTION teacher_thesis_ids() RETURNS SETOF integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = uni, pg_temp AS $$
    SELECT thesis_id FROM thesis WHERE mentor_teacher_id = (SELECT app_user_id())
    UNION
    SELECT thesis_id FROM thesis_committee WHERE teacher_id = (SELECT app_user_id())
$$;

-- students the teacher works with: on the teacher's courses, as thesis
-- candidates, or as supervised interns
CREATE FUNCTION teacher_student_ids() RETURNS SETOF integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = uni, pg_temp AS $$
    SELECT e.student_id
    FROM enrollment e
    JOIN teaching_assignment t ON t.offering_id = e.offering_id
    WHERE t.teacher_id = (SELECT app_user_id())
    UNION
    SELECT student_id FROM thesis WHERE thesis_id IN (SELECT teacher_thesis_ids())
    UNION
    SELECT student_id FROM internship WHERE supervisor_teacher_id = (SELECT app_user_id())
$$;

-- Returns NULL when the user is not actually a dean, so a teacher who is
-- given the dean role by mistake (or by an attack) sees nothing.
CREATE FUNCTION dean_faculty_id() RETURNS integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = uni, pg_temp AS $$
    SELECT faculty_id FROM faculty WHERE dean_teacher_id = (SELECT app_user_id())
$$;

-- offerings of courses that belong to the dean's faculty
CREATE FUNCTION dean_offering_ids() RETURNS SETOF integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = uni, pg_temp AS $$
    SELECT o.offering_id
    FROM course_offering o
    JOIN course c     ON c.course_id = o.course_id
    JOIN department d ON d.department_id = c.department_id
    WHERE d.faculty_id = dean_faculty_id()
$$;

-- students of the dean's faculty (by study program)
CREATE FUNCTION dean_own_student_ids() RETURNS SETOF integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = uni, pg_temp AS $$
    SELECT s.student_id
    FROM student s JOIN study_program g ON g.program_id = s.program_id
    WHERE g.faculty_id = dean_faculty_id()
$$;

-- students of the faculty plus students of other faculties taking its courses
CREATE FUNCTION dean_student_ids() RETURNS SETOF integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = uni, pg_temp AS $$
    SELECT dean_own_student_ids()
    UNION
    SELECT e.student_id FROM enrollment e
    WHERE e.offering_id IN (SELECT dean_offering_ids())
$$;

-- enrollments of the faculty's students and enrollments in the faculty's courses
CREATE FUNCTION dean_enrollment_ids() RETURNS SETOF integer
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = uni, pg_temp AS $$
    SELECT e.enrollment_id FROM enrollment e
    WHERE e.offering_id IN (SELECT dean_offering_ids())
       OR e.student_id IN (SELECT dean_own_student_ids())
$$;

-- Aggregated tuition for the dean: totals per faculty and year,
-- never individual payments.  Runs with the owner's rights on purpose
-- (no security_invoker): the dean has no access to tuition_payment itself.
CREATE VIEW v_faculty_tuition_summary AS
SELECT f.faculty_id,
       f.name                          AS faculty_name,
       y.label                         AS academic_year,
       count(DISTINCT p.student_id)    AS paying_students,
       sum(p.amount_eur)               AS total_paid_eur
FROM tuition_payment p
JOIN student s       ON s.student_id = p.student_id
JOIN study_program g ON g.program_id = s.program_id
JOIN faculty f       ON f.faculty_id = g.faculty_id
JOIN academic_year y ON y.academic_year_id = p.academic_year_id
WHERE f.faculty_id = dean_faculty_id()
GROUP BY f.faculty_id, f.name, y.label;
COMMENT ON VIEW v_faculty_tuition_summary IS
    'Total tuition paid per academic year for the dean''s own faculty (aggregated, no individual payments)';

RESET ROLE;

REVOKE EXECUTE ON FUNCTION app_user_id(), teacher_offering_ids(), teacher_thesis_ids(),
                           teacher_student_ids(), dean_faculty_id(), dean_offering_ids(),
                           dean_own_student_ids(), dean_student_ids(), dean_enrollment_ids()
       FROM PUBLIC;
GRANT  EXECUTE ON FUNCTION app_user_id(), teacher_offering_ids(), teacher_thesis_ids(),
                           teacher_student_ids(), dean_faculty_id(), dean_offering_ids(),
                           dean_own_student_ids(), dean_student_ids(), dean_enrollment_ids()
       TO app_student, app_teacher, app_dean, app_student_services, app_admin;

-- only the authentication login may issue tokens; nobody but uni_owner may sign
REVOKE EXECUTE ON FUNCTION sec.sign(text), sec.issue_token(name, integer, interval) FROM PUBLIC;
GRANT  USAGE   ON SCHEMA sec TO nl2sql_auth;
GRANT  EXECUTE ON FUNCTION sec.issue_token(name, integer, interval) TO nl2sql_auth;

-- ---------------------------------------------------------------------
-- Table and column privileges
-- ---------------------------------------------------------------------
GRANT USAGE ON SCHEMA uni TO app_student, app_teacher, app_dean, app_student_services, app_admin;

-- Public catalogue: everyone may read it
GRANT SELECT ON location, faculty, department, study_program, program_module, academic_year,
                tuition_fee, course, elective_group, curriculum, course_prerequisite, room,
                scholarship_type, fee_item, course_offering, teaching_assignment, class_session,
                assessment_component, exam_period, exam, company, survey, survey_question,
                consultation_slot
      TO app_student, app_teacher, app_dean, app_student_services, app_admin;

-- Teachers and staff: contact data for everyone, personal data only for services/admin
GRANT SELECT (teacher_id, first_name, last_name, title, department_id, location_id, email) ON teacher
      TO app_student, app_teacher, app_dean;
GRANT SELECT ON teacher TO app_student_services, app_admin;
GRANT SELECT (staff_id, first_name, last_name, unit, location_id, email) ON staff
      TO app_student, app_teacher, app_dean;
GRANT SELECT ON staff TO app_student_services, app_admin;

-- Student: all columns for the student (own row) and services;
-- teachers and deans see only non-sensitive columns
GRANT SELECT ON student TO app_student, app_student_services, app_admin;
GRANT SELECT (student_id, index_number, first_name, last_name, email, program_id, module_id,
              enrollment_year, year_of_study, study_mode, location_id, status, graduation_date)
      ON student TO app_teacher, app_dean;

-- Yearly enrollment: tuition amount and payment plan are not for teachers and deans
GRANT SELECT ON year_enrollment TO app_student, app_student_services, app_admin;
GRANT SELECT (year_enrollment_id, student_id, academic_year_id, year_of_study, enrollment_type,
              study_mode, location_id, enrolled_on)
      ON year_enrollment TO app_teacher, app_dean;

-- Study records: rows restricted by RLS below
GRANT SELECT ON enrollment, component_score, exam_registration, attendance
      TO app_student, app_teacher, app_dean, app_student_services, app_admin;
GRANT SELECT ON thesis, thesis_committee, internship
      TO app_student, app_teacher, app_dean, app_student_services, app_admin;
GRANT SELECT ON exam_recognition, student_scholarship
      TO app_student, app_dean, app_student_services, app_admin;
GRANT SELECT ON consultation_booking, announcement
      TO app_student, app_teacher, app_dean, app_student_services, app_admin;

-- Money and requests: the student (own rows) and services
GRANT SELECT ON tuition_payment, service_request TO app_student, app_student_services, app_admin;
GRANT SELECT ON v_faculty_tuition_summary TO app_dean;

-- Surveys: answers are anonymous and never visible to students;
-- participation (who filled it in) is visible only to the student and services
GRANT SELECT ON survey_answer TO app_teacher, app_dean, app_student_services, app_admin;
GRANT SELECT ON survey_participation TO app_student, app_student_services, app_admin;

-- Views (each one also obeys the RLS of its underlying tables)
GRANT SELECT ON v_enrollment_points, v_passed_course
      TO app_student, app_teacher, app_dean, app_student_services, app_admin;
GRANT SELECT ON v_student_credit TO app_student, app_dean, app_student_services, app_admin;
GRANT SELECT ON v_course_survey_summary TO app_teacher, app_dean, app_student_services, app_admin;

-- ---------------------------------------------------------------------
-- Row-level security
-- ---------------------------------------------------------------------
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['student', 'year_enrollment', 'student_scholarship', 'tuition_payment',
                             'service_request', 'enrollment', 'attendance', 'component_score',
                             'exam_registration', 'exam_recognition', 'internship', 'thesis',
                             'thesis_committee', 'survey_answer', 'survey_participation',
                             'consultation_booking', 'announcement'] LOOP
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        -- student services and admin see every row
        EXECUTE format('CREATE POLICY %I ON %I FOR SELECT TO app_student_services, app_admin USING (true)',
                       t || '_all', t);
    END LOOP;
END $$;

-- student
CREATE POLICY student_self ON student FOR SELECT TO app_student
    USING (student_id = (SELECT app_user_id()));
CREATE POLICY student_of_teacher ON student FOR SELECT TO app_teacher
    USING (student_id IN (SELECT teacher_student_ids()));
CREATE POLICY student_of_dean ON student FOR SELECT TO app_dean
    USING (student_id IN (SELECT dean_student_ids()));

-- tables with a student_id column: own rows for students
CREATE POLICY year_enrollment_self   ON year_enrollment     FOR SELECT TO app_student USING (student_id = (SELECT app_user_id()));
CREATE POLICY scholarship_self       ON student_scholarship FOR SELECT TO app_student USING (student_id = (SELECT app_user_id()));
CREATE POLICY payment_self           ON tuition_payment     FOR SELECT TO app_student USING (student_id = (SELECT app_user_id()));
CREATE POLICY request_self           ON service_request     FOR SELECT TO app_student USING (student_id = (SELECT app_user_id()));
CREATE POLICY recognition_self       ON exam_recognition    FOR SELECT TO app_student USING (student_id = (SELECT app_user_id()));
CREATE POLICY internship_self        ON internship          FOR SELECT TO app_student USING (student_id = (SELECT app_user_id()));
CREATE POLICY thesis_self            ON thesis              FOR SELECT TO app_student USING (student_id = (SELECT app_user_id()));
CREATE POLICY participation_self     ON survey_participation FOR SELECT TO app_student USING (student_id = (SELECT app_user_id()));
CREATE POLICY booking_self           ON consultation_booking FOR SELECT TO app_student USING (student_id = (SELECT app_user_id()));
CREATE POLICY enrollment_self        ON enrollment          FOR SELECT TO app_student USING (student_id = (SELECT app_user_id()));

-- ... and the same tables for teachers and deans
CREATE POLICY year_enrollment_of_teacher ON year_enrollment FOR SELECT TO app_teacher
    USING (student_id IN (SELECT teacher_student_ids()));
CREATE POLICY year_enrollment_of_dean ON year_enrollment FOR SELECT TO app_dean
    USING (student_id IN (SELECT dean_student_ids()));
CREATE POLICY scholarship_of_dean ON student_scholarship FOR SELECT TO app_dean
    USING (student_id IN (SELECT dean_own_student_ids()));
CREATE POLICY recognition_of_dean ON exam_recognition FOR SELECT TO app_dean
    USING (student_id IN (SELECT dean_own_student_ids()));
CREATE POLICY internship_of_teacher ON internship FOR SELECT TO app_teacher
    USING (supervisor_teacher_id = (SELECT app_user_id()));
CREATE POLICY internship_of_dean ON internship FOR SELECT TO app_dean
    USING (student_id IN (SELECT dean_own_student_ids()));
CREATE POLICY thesis_of_teacher ON thesis FOR SELECT TO app_teacher
    USING (thesis_id IN (SELECT teacher_thesis_ids()));
CREATE POLICY thesis_of_dean ON thesis FOR SELECT TO app_dean
    USING (student_id IN (SELECT dean_own_student_ids()));
CREATE POLICY booking_of_teacher ON consultation_booking FOR SELECT TO app_teacher, app_dean
    USING (slot_id IN (SELECT slot_id FROM consultation_slot WHERE teacher_id = (SELECT app_user_id())));

-- thesis committee follows the thesis
CREATE POLICY committee_self ON thesis_committee FOR SELECT TO app_student
    USING (thesis_id IN (SELECT thesis_id FROM thesis WHERE student_id = (SELECT app_user_id())));
CREATE POLICY committee_of_teacher ON thesis_committee FOR SELECT TO app_teacher
    USING (thesis_id IN (SELECT teacher_thesis_ids()));
CREATE POLICY committee_of_dean ON thesis_committee FOR SELECT TO app_dean
    USING (thesis_id IN (SELECT thesis_id FROM thesis WHERE student_id IN (SELECT dean_own_student_ids())));

-- enrollment and everything that hangs off an enrollment
CREATE POLICY enrollment_of_teacher ON enrollment FOR SELECT TO app_teacher
    USING (offering_id IN (SELECT teacher_offering_ids()));
CREATE POLICY enrollment_of_dean ON enrollment FOR SELECT TO app_dean
    USING (enrollment_id IN (SELECT dean_enrollment_ids()));

CREATE POLICY score_self ON component_score FOR SELECT TO app_student
    USING (enrollment_id IN (SELECT enrollment_id FROM enrollment WHERE student_id = (SELECT app_user_id())));
CREATE POLICY score_of_teacher ON component_score FOR SELECT TO app_teacher
    USING (enrollment_id IN (SELECT enrollment_id FROM enrollment
                             WHERE offering_id IN (SELECT teacher_offering_ids())));
CREATE POLICY score_of_dean ON component_score FOR SELECT TO app_dean
    USING (enrollment_id IN (SELECT dean_enrollment_ids()));

CREATE POLICY registration_self ON exam_registration FOR SELECT TO app_student
    USING (enrollment_id IN (SELECT enrollment_id FROM enrollment WHERE student_id = (SELECT app_user_id())));
CREATE POLICY registration_of_teacher ON exam_registration FOR SELECT TO app_teacher
    USING (enrollment_id IN (SELECT enrollment_id FROM enrollment
                             WHERE offering_id IN (SELECT teacher_offering_ids())));
CREATE POLICY registration_of_dean ON exam_registration FOR SELECT TO app_dean
    USING (enrollment_id IN (SELECT dean_enrollment_ids()));

CREATE POLICY attendance_self ON attendance FOR SELECT TO app_student
    USING (enrollment_id IN (SELECT enrollment_id FROM enrollment WHERE student_id = (SELECT app_user_id())));
CREATE POLICY attendance_of_teacher ON attendance FOR SELECT TO app_teacher
    USING (enrollment_id IN (SELECT enrollment_id FROM enrollment
                             WHERE offering_id IN (SELECT teacher_offering_ids())));
CREATE POLICY attendance_of_dean ON attendance FOR SELECT TO app_dean
    USING (enrollment_id IN (SELECT dean_enrollment_ids()));

-- anonymous survey answers: teachers see their own courses, deans their faculty's courses
CREATE POLICY survey_answer_of_teacher ON survey_answer FOR SELECT TO app_teacher
    USING (offering_id IN (SELECT teacher_offering_ids()));
CREATE POLICY survey_answer_of_dean ON survey_answer FOR SELECT TO app_dean
    USING (offering_id IN (SELECT dean_offering_ids()));

-- announcements: university-wide, own faculty, own courses
CREATE POLICY announcement_for_student ON announcement FOR SELECT TO app_student
    USING ((offering_id IS NULL AND faculty_id IS NULL)
        OR faculty_id = (SELECT g.faculty_id FROM student s JOIN study_program g USING (program_id)
                         WHERE s.student_id = (SELECT app_user_id()))
        OR offering_id IN (SELECT offering_id FROM enrollment WHERE student_id = (SELECT app_user_id())));
CREATE POLICY announcement_for_teacher ON announcement FOR SELECT TO app_teacher
    USING ((offering_id IS NULL AND faculty_id IS NULL)
        OR faculty_id = (SELECT d.faculty_id FROM teacher t JOIN department d USING (department_id)
                         WHERE t.teacher_id = (SELECT app_user_id()))
        OR offering_id IN (SELECT teacher_offering_ids()));
CREATE POLICY announcement_for_dean ON announcement FOR SELECT TO app_dean
    USING ((offering_id IS NULL AND faculty_id IS NULL)
        OR faculty_id = dean_faculty_id()
        OR offering_id IN (SELECT dean_offering_ids()));

-- ---------------------------------------------------------------------
-- Closing side doors
-- ---------------------------------------------------------------------

-- The identity lives in the setting app.identity.  A generated query could
-- try to change it (or the current role) from inside a SELECT:
--     SELECT set_config('app.identity', '...', true)
--     UPDATE pg_settings SET setting = '...' WHERE name = 'role'
-- Both routes are closed for everyone except superusers.  A separate
-- SET LOCAL app.identity statement cannot be forbidden, which is why the
-- token is signed (see the top of this file): without the key a changed
-- token is rejected.
REVOKE EXECUTE ON FUNCTION pg_catalog.set_config(text, text, boolean) FROM PUBLIC;
REVOKE UPDATE  ON pg_catalog.pg_settings FROM PUBLIC;

-- Nothing in the public schema, no temporary tables, connect only via app roles
REVOKE ALL ON SCHEMA public FROM PUBLIC;
DO $$
BEGIN
    EXECUTE format('REVOKE ALL ON DATABASE %I FROM PUBLIC', current_database());
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO nl2sql_student, nl2sql_teacher, '
                   'nl2sql_dean, nl2sql_services, nl2sql_admin, nl2sql_auth', current_database());
END $$;

-- Session defaults for the application logins: read-only transactions,
-- a time limit against expensive generated queries, unqualified table names
DO $$
DECLARE r text;
BEGIN
    FOREACH r IN ARRAY ARRAY['nl2sql_student', 'nl2sql_teacher', 'nl2sql_dean',
                             'nl2sql_services', 'nl2sql_admin'] LOOP
        EXECUTE format('ALTER ROLE %I SET default_transaction_read_only = on', r);
        EXECUTE format('ALTER ROLE %I SET statement_timeout = %L', r, '5s');
        EXECUTE format('ALTER ROLE %I SET search_path = uni', r);
    END LOOP;
END $$;
