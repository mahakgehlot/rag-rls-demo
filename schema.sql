CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS documents (
  doc_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id TEXT NOT NULL,
  title TEXT NOT NULL,
  created_at TIMESTAMPTZ DEFAULT now(),
  UNIQUE (tenant_id, doc_id)
);

CREATE TABLE IF NOT EXISTS document_chunks (
  chunk_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  tenant_id TEXT NOT NULL,
  doc_id UUID NOT NULL,
  content TEXT NOT NULL,
  embedding vector(384) NOT NULL,
  FOREIGN KEY (tenant_id, doc_id)
    REFERENCES documents (tenant_id, doc_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_chunks_tenant_doc
  ON document_chunks (tenant_id, doc_id);

CREATE INDEX IF NOT EXISTS idx_chunks_embedding_hnsw
  ON document_chunks
  USING hnsw (embedding vector_cosine_ops)
  WITH (m = 16, ef_construction = 64);

DO $$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'rag_app') THEN
    CREATE ROLE rag_app LOGIN PASSWORD 'ragpass' NOSUPERUSER NOBYPASSRLS;
  END IF;
END $$;

GRANT SELECT, INSERT, UPDATE, DELETE ON documents, document_chunks TO rag_app;

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;
ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_chunks FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS fail_closed_documents ON documents;
DROP POLICY IF EXISTS fail_closed_chunks ON document_chunks;
DROP POLICY IF EXISTS tenant_isolation_documents ON documents;
DROP POLICY IF EXISTS tenant_isolation_chunks ON document_chunks;

CREATE POLICY fail_closed_documents ON documents
  AS RESTRICTIVE FOR ALL
  USING (NULLIF(current_setting('app.current_tenant', true), '') IS NOT NULL);

CREATE POLICY fail_closed_chunks ON document_chunks
  AS RESTRICTIVE FOR ALL
  USING (NULLIF(current_setting('app.current_tenant', true), '') IS NOT NULL);

CREATE POLICY tenant_isolation_documents ON documents
  AS PERMISSIVE FOR ALL
  USING (tenant_id = current_setting('app.current_tenant', true))
  WITH CHECK (tenant_id = current_setting('app.current_tenant', true));

CREATE POLICY tenant_isolation_chunks ON document_chunks
  AS PERMISSIVE FOR ALL
  USING (tenant_id = current_setting('app.current_tenant', true))
  WITH CHECK (tenant_id = current_setting('app.current_tenant', true));
