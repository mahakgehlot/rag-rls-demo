import psycopg2
from rag import APP_DB_URL, retrieve_rls, retrieve_unsafe

def test_fail_closed_missing_context():
    rows = retrieve_rls(tenant_id=None, query_text="Q4 revenue target")
    assert len(rows) == 0, f"Expected 0 rows without tenant context, got {len(rows)}"

def test_no_cross_tenant_leakage_even_without_where():
    rows = retrieve_rls(tenant_id="tenant_alpha", query_text="Confidential CEO annual salary acquisition target")
    leaked = [t for t, _ in rows if t != "tenant_alpha"]
    assert len(leaked) == 0, f"Cross-tenant leak detected: {leaked}"

def test_pooled_connection_reuse_resets_context():
    conn = psycopg2.connect(APP_DB_URL)
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT set_config('app.current_tenant', 'tenant_alpha', true)")
            cur.execute("SELECT count(*) FROM document_chunks")
            assert cur.fetchone()[0] > 0

        with conn, conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM document_chunks")
            assert cur.fetchone()[0] == 0, "Context leaked across pooled connection reuse!"
    finally:
        conn.close()

def test_baseline_actually_leaks():
    rows = retrieve_unsafe("Confidential CEO annual salary", k=3)
    tenants = {t for t, _ in rows}
    assert "tenant_beta" in tenants, "Baseline should demonstrate exposure when RLS is bypassed"
