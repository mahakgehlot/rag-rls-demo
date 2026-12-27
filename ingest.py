import psycopg2
from fastembed import TextEmbedding

APP_DB_URL = "postgresql://rag_app:ragpass@localhost:5433/postgres"
model = TextEmbedding(model_name="BAAI/bge-small-en-v1.5")

DATA = {
    "tenant_alpha": {
        "title": "Acme Corp Internal Report",
        "chunks": [
            "Acme Corp Q4 revenue target is $12 million with a 15% profit margin.",
            "Project Apollo budget for Acme Corp is $500,000 approved by the CFO.",
            "Acme Corp API key rotation policy requires rotating production keys every 90 days.",
            "Acme Corp office headquarters is located in Bengaluru, India.",
        ],
    },
    "tenant_beta": {
        "title": "Globex Inc Confidential Memo",
        "chunks": [
            "Globex Inc Q4 revenue target is $2 million due to supply chain delays.",
            "Project Apollo budget for Globex Inc is $90,000 capped for Phase 1.",
            "Confidential: Globex Inc CEO annual salary is $400,000 plus equity bonus.",
            "Globex Inc secret acquisition target for next quarter is Initech Systems.",
        ],
    },
}

def main():
    conn = psycopg2.connect(APP_DB_URL)
    try:
        for tenant_id, payload in DATA.items():
            with conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT set_config('app.current_tenant', %s, true)", (tenant_id,))
                    cur.execute(
                        "INSERT INTO documents (tenant_id, title) VALUES (%s, %s) RETURNING doc_id",
                        (tenant_id, payload["title"]),
                    )
                    doc_id = cur.fetchone()[0]

                    vectors = list(model.embed(payload["chunks"]))
                    for text, vec in zip(payload["chunks"], vectors):
                        cur.execute(
                            """
                            INSERT INTO document_chunks (tenant_id, doc_id, content, embedding)
                            VALUES (%s, %s, %s, %s::vector)
                            """,
                            (tenant_id, doc_id, text, vec.tolist()),
                        )
            print(f"Inserted {len(payload['chunks'])} chunks for {tenant_id}")
    finally:
        conn.close()

if __name__ == "__main__":
    main()
