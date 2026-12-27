import os
import psycopg2
from fastembed import TextEmbedding

APP_DB_URL = "postgresql://rag_app:ragpass@localhost:5433/postgres"
ADMIN_DB_URL = "postgresql://postgres:postgres@localhost:5433/postgres"

_model = None
def get_model():
    global _model
    if _model is None:
        _model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")
    return _model

def embed_query(text: str):
    return next(get_model().embed([text])).tolist()

def retrieve_unsafe(query_text: str, k: int = 3):
    """Baseline: simulates missing filter / superuser bypass (NO RLS)."""
    vec = embed_query(query_text)
    conn = psycopg2.connect(ADMIN_DB_URL)
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT tenant_id, content
                FROM document_chunks
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (vec, k),
            )
            return cur.fetchall()
    finally:
        conn.close()

def retrieve_rls(tenant_id: str | None, query_text: str, k: int = 3):
    """Deterministic RLS retrieval as non-superuser rag_app (NO WHERE clause)."""
    vec = embed_query(query_text)
    conn = psycopg2.connect(APP_DB_URL)
    try:
        with conn, conn.cursor() as cur:
            if tenant_id is not None:
                cur.execute("SELECT set_config('app.current_tenant', %s, true)", (tenant_id,))
            cur.execute("SET LOCAL hnsw.iterative_scan = relaxed_order")
            cur.execute("SET LOCAL hnsw.ef_search = 100")
            cur.execute(
                """
                SELECT tenant_id, content
                FROM document_chunks
                ORDER BY embedding <=> %s::vector
                LIMIT %s
                """,
                (vec, k),
            )
            return cur.fetchall()
    finally:
        conn.close()

def generate_answer(query: str, chunks: list[tuple[str, str]]) -> str:
    if not chunks:
        return "No authorized documents found for this tenant context. (Access denied / fail-closed)"

    context = "\n".join([f"- {content}" for _, content in chunks])
    api_key = os.getenv("GEMINI_API_KEY")

    if api_key:
        from google import genai
        client = genai.Client(api_key=api_key)
        prompt = (
            "Answer the question strictly using ONLY the context below. "
            "If the answer is not in the context, say you do not have that information.\n\n"
            f"Context:\n{context}\n\nQuestion: {query}"
        )
        resp = client.models.generate_content(model="gemini-3.5-flash-lite", contents=prompt)
        return resp.text

    return f"[Offline Grounded Output — set GEMINI_API_KEY for LLM prose]\nRelevant facts:\n{context}"
