-- =====================================================================
-- 01_roles.sql  --  database roles
--
-- Three kinds of roles:
--   uni_owner       owns the schema and tables (NOLOGIN, not superuser)
--   app_*           permission roles: what each user type may read
--   nl2sql_*        login roles used by the NL->SQL application,
--                   one per user type, each a member of ONE app_* role
--
-- Why one login role per user type instead of a single app login that is a
-- member of all app_* roles?  PostgreSQL lets a session switch (SET ROLE) to
-- any role its *session user* belongs to.  With a single all-powerful login,
-- a generated query that managed to run SET ROLE could escalate from student
-- to student services.  With nl2sql_student only ever belonging to
-- app_student, there is nothing to escalate to.
--
-- Passwords below are for LOCAL DEVELOPMENT ONLY.
-- =====================================================================

CREATE ROLE uni_owner NOLOGIN;

-- permission roles (no login)
CREATE ROLE app_student          NOLOGIN;
CREATE ROLE app_teacher          NOLOGIN;
CREATE ROLE app_dean             NOLOGIN;
CREATE ROLE app_student_services NOLOGIN;
CREATE ROLE app_admin            NOLOGIN;

-- login roles used by the application (one connection pool per role)
CREATE ROLE nl2sql_student  LOGIN PASSWORD 'dev_student'  IN ROLE app_student;
CREATE ROLE nl2sql_teacher  LOGIN PASSWORD 'dev_teacher'  IN ROLE app_teacher;
CREATE ROLE nl2sql_dean     LOGIN PASSWORD 'dev_dean'     IN ROLE app_dean;
CREATE ROLE nl2sql_services LOGIN PASSWORD 'dev_services' IN ROLE app_student_services;
CREATE ROLE nl2sql_admin    LOGIN PASSWORD 'dev_admin'    IN ROLE app_admin;

-- login role of the authentication step: it can only issue signed identity
-- tokens (sec.issue_token, see 04_security.sql) and cannot read any data
CREATE ROLE nl2sql_auth     LOGIN PASSWORD 'dev_auth';

-- login role of the retrieval step (RAG): reads and fills the knowledge base
-- in the schema rag (see 06_rag.sql) and cannot read any university data
CREATE ROLE nl2sql_rag      LOGIN PASSWORD 'dev_rag';
