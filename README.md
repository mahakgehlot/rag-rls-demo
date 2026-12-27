# Deterministic Tenant Isolation in Multi-Tenant RAG (PostgreSQL RLS + pgvector)

A working mini-project implementation demonstrating how to enforce **deterministic tenant isolation** inside a pooled multi-tenant Retrieval-Augmented Generation (RAG) chatbot using **PostgreSQL 16 Row-Level Security (RLS)** and **pgvector 0.8.0**.

> **Academic Context:** B.E. AI & ML Mini Project (24AM5PWMPW), BMS College of Engineering, Bengaluru (A.Y. 2026–2027)  
> **Team:** G Vignesh (`1BF24AI063`) & Gehlot Mahak Nilesh (`1BF24AI067`)  
> **Guide:** Vamshi M Jois

---

## 1. What Problem Does This Solve?

When multiple companies (tenants) share the same vector database in a RAG system:
* **System prompts / LLM guardrails** are probabilistic—prompt-injection attacks can trick the LLM into leaking another tenant's data.
* **Application-level `WHERE` filters** are fragile—if a single query omits `WHERE tenant_id = ...`, data leaks across tenants.
* **Separate databases/indexes per tenant** do not scale well in memory or maintenance cost.

**Our Solution:** Enforce tenant isolation **inside PostgreSQL itself** using `FORCE ROW LEVEL SECURITY` and transaction-scoped session variables (`set_config`). Even if the application code omits the `WHERE tenant_id` clause, or a user tries a prompt-injection attack, PostgreSQL blocks unauthorized rows before they reach the LLM.

---

## 2. How the Architecture Works

Every query goes through two layers:

1. **Tenant-Tagged Ingestion (`ingest.py`)**
   * Uses `fastembed` (`BAAI/bge-small-en-v1.5`, 384 dimensions, ONNX—no PyTorch required).
   * Inserts documents for two simulated tenants with deliberate semantic collisions:
     * **`tenant_alpha` (Acme Corp):** Q4 revenue target `$12M`, Project Apollo budget `$500,000`, API key rotation policy, Bengaluru HQ.
     * **`tenant_beta` (Globex Inc):** Q4 revenue target `$2M`, Project Apollo budget `$90,000`, confidential CEO salary `$400,000`, secret acquisition target.
   * Each insert runs inside a transaction bound via `set_config('app.current_tenant', tenant_id, true)` so the database's `WITH CHECK` policy validates writes.

2. **RLS-Enforced Retrieval & Generation (`rag.py` + `app.py`)**
   * Connects as a restricted, non-superuser role **`rag_app`** (`NOSUPERUSER NOBYPASSRLS`).
   * Inside each transaction:
     ```sql
     SELECT set_config('app.current_tenant', :tenant_id, true);
     SET LOCAL hnsw.iterative_scan = relaxed_order;
     SET LOCAL hnsw.ef_search = 100;
     SELECT tenant_id, content FROM document_chunks
       ORDER BY embedding <=> :query_vec LIMIT :k;
     ```
   * **Notice there is NO `WHERE tenant_id` clause in the query.** Two RLS policies enforce isolation automatically:
     * **`RESTRICTIVE` fail-closed policy:** Returns 0 rows if `app.current_tenant` is missing or empty.
     * **`PERMISSIVE` tenant policy:** Only allows rows where `tenant_id` matches the active transaction setting.
   * Only authorized chunks are passed to **Gemini (`gemini-3.5-flash-lite`)** to generate the response.

---

## 3. Project Structure

```text
rag-rls-demo/
├── schema.sql          # PostgreSQL tables, HNSW index, rag_app role, and RLS policies
├── ingest.py           # Generates 384-dim embeddings & inserts synthetic multi-tenant data
├── rag.py              # Unsafe baseline vs. RLS-enforced retrieval + Gemini LLM generation
├── test_isolation.py   # Automated pytest security suite (CTLR = 0% proof)
├── app.py              # Streamlit conversational chatbot UI with live chunk inspector
├── requirements.txt    # Python dependencies
├── .gitignore          # Excludes venv/, cache, and secret files
└── README.md           # This guide
