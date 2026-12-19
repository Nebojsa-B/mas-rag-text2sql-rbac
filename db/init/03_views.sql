-- =====================================================================
-- 03_views.sql  --  helper views
--
-- security_invoker = true: the view is evaluated with the privileges and
-- row-level security of the user who queries it, so a student querying
-- v_passed_course still sees only their own rows.  Without this flag a
-- view runs with its owner's rights and would silently bypass RLS.
-- =====================================================================

SET ROLE uni_owner;
SET search_path = uni;

CREATE VIEW v_enrollment_points WITH (security_invoker = true) AS
SELECT e.enrollment_id,
       e.student_id,
       e.offering_id,
       o.course_id,
       o.academic_year_id,
       coalesce(s.points, 0)              AS pre_exam_points,
       coalesce(s.points, 0) >= 30        AS eligible_for_exam
FROM enrollment e
JOIN course_offering o ON o.offering_id = e.offering_id
LEFT JOIN (
    SELECT enrollment_id, sum(points) AS points
    FROM component_score
    GROUP BY enrollment_id
) s ON s.enrollment_id = e.enrollment_id;

COMMENT ON VIEW v_enrollment_points IS
    'Pre-exam points per enrollment (max 70). eligible_for_exam = at least 30 points, the condition for registering the exam';

CREATE VIEW v_passed_course WITH (security_invoker = true) AS
SELECT e.student_id,
       o.course_id,
       o.offering_id,
       o.academic_year_id,
       r.grade,
       r.total_points,
       x.exam_date,
       c.ects
FROM exam_registration r
JOIN exam x            ON x.exam_id = r.exam_id
JOIN enrollment e      ON e.enrollment_id = r.enrollment_id
JOIN course_offering o ON o.offering_id = e.offering_id
JOIN course c          ON c.course_id = o.course_id
WHERE r.status = 'passed';

COMMENT ON VIEW v_passed_course IS
    'Courses passed by exam (položeni ispiti) with final grade (6-10) and ECTS. Recognized exams, internships and theses are in v_student_credit';

CREATE VIEW v_student_credit WITH (security_invoker = true) AS
SELECT p.student_id, p.course_id, p.grade, p.ects, p.exam_date AS completed_on, 'exam'::text AS source
FROM v_passed_course p
UNION ALL
SELECT r.student_id, r.course_id, r.grade, c.ects, r.decision_date, 'recognition'
FROM exam_recognition r JOIN course c ON c.course_id = r.course_id
UNION ALL
SELECT i.student_id, i.course_id, NULL::smallint, c.ects, i.end_date, 'internship'
FROM internship i JOIN course c ON c.course_id = i.course_id
WHERE i.status = 'completed'
UNION ALL
SELECT t.student_id, t.course_id, t.grade, c.ects, t.defense_date, 'thesis'
FROM thesis t JOIN course c ON c.course_id = t.course_id
WHERE t.status = 'defended';

COMMENT ON VIEW v_student_credit IS
    'Every completed course of a student with its ECTS: passed exams, recognized exams (priznati ispiti), completed internships (no grade) and defended theses. Sum ects for total ESPB; average grade ignores NULL grades';

CREATE VIEW v_course_survey_summary WITH (security_invoker = true) AS
SELECT a.survey_id,
       a.offering_id,
       q.question_no,
       q.text                     AS question,
       q.target,
       count(*)                   AS answers,
       round(avg(a.score), 2)     AS average_score
FROM survey_answer a
JOIN survey_question q ON q.question_id = a.question_id
GROUP BY a.survey_id, a.offering_id, q.question_no, q.text, q.target
HAVING count(*) >= 5;

COMMENT ON VIEW v_course_survey_summary IS
    'Average survey score per course offering and question. Groups with fewer than 5 answers are hidden to protect anonymity';

RESET ROLE;
