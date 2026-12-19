-- =====================================================================
-- 06_rag.sql  --  knowledge base for retrieval-augmented generation (RAG)
--
-- The documents that the RAG approaches add to the prompt (table
-- descriptions, business rules, question -> SQL examples; built from
-- eval/rag/knowledge.yaml) are stored here together with their embeddings,
-- using the pgvector extension.  Retrieval is one SQL query: the documents
-- closest to the question by cosine distance (operator <=>).
--
-- Search is exact (no approximate index): with about a hundred documents a
-- full scan takes a few milliseconds and always returns the true nearest
-- documents.  With many thousands of documents an HNSW index would be added:
--     CREATE INDEX ON rag.document USING hnsw (embedding vector_cosine_ops);
-- (the column then needs a fixed dimension, e.g. vector(1024) for bge-m3).
--
-- Separation from the university data:
--   - the schema rag is used only by the login nl2sql_rag (the retrieval
--     step of the application), which has no rights in the schema uni,
--   - the user logins (nl2sql_student ...) have no access to rag, so a
--     generated query cannot read or change the knowledge base.
-- =====================================================================

CREATE SCHEMA rag AUTHORIZATION uni_owner;
REVOKE ALL ON SCHEMA rag FROM PUBLIC;
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA rag;

-- one row: which embedding model and which version of the knowledge base
-- the stored vectors belong to (checked before every search)
CREATE TABLE rag.index_info (
    singleton  boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    embedder   text        NOT NULL,
    knowledge  text        NOT NULL,     -- hash of knowledge.yaml + schema description
    created    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE rag.document (
    id         text PRIMARY KEY,                 -- table name, rule id (R01) or example id (E01)
    kind       text NOT NULL CHECK (kind IN ('table', 'rule', 'example')),
    position   integer NOT NULL,                 -- order in the knowledge base (tie-breaker)
    content    text NOT NULL,                    -- text that goes into the prompt
    embed_text text NOT NULL,                    -- text that was embedded
    embedding  rag.vector NOT NULL               -- normalized, so cosine = dot product
);
COMMENT ON TABLE rag.document IS 'RAG knowledge base: documents and their embeddings (pgvector)';

ALTER TABLE rag.index_info OWNER TO uni_owner;
ALTER TABLE rag.document   OWNER TO uni_owner;

GRANT USAGE ON SCHEMA rag TO nl2sql_rag;
GRANT SELECT, INSERT, UPDATE, DELETE ON rag.index_info, rag.document TO nl2sql_rag;

DO $$
BEGIN
    EXECUTE format('GRANT CONNECT ON DATABASE %I TO nl2sql_rag', current_database());
END $$;
ALTER ROLE nl2sql_rag SET search_path = rag;
ALTER ROLE nl2sql_rag SET statement_timeout = '30s';
