import streamlit as st
from rag import retrieve_unsafe, retrieve_rls, generate_answer

st.set_page_config(page_title="Multi-Tenant RAG Chatbot", layout="wide")
st.title("Multi-Tenant RAG Chatbot (PostgreSQL RLS + pgvector)")

mode = st.sidebar.selectbox(
    "Select Access Mode",
    [
        "RLS Enforced: tenant_alpha (Acme Corp)",
        "RLS Enforced: tenant_beta (Globex Inc)",
        "RLS Enforced: Missing Context (Fail-Closed)",
        "Unsafe Baseline (No RLS / Omitted Filter)",
    ],
)

if st.sidebar.button("Clear Current Chat"):
    st.session_state.setdefault("chats", {})[mode] = []
    st.rerun()

# Keep separate chat history per mode so UI state never leaks across tenants
chats = st.session_state.setdefault("chats", {})
messages = chats.setdefault(mode, [])

# Render existing conversation
for msg in messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg["role"] == "assistant" and "chunks" in msg:
            with st.expander(f"Retrieved DB Chunks ({len(msg['chunks'])})"):
                if not msg["chunks"]:
                    st.warning("0 rows returned (blocked by RESTRICTIVE fail-closed RLS policy).")
                else:
                    for tenant_id, content in msg["chunks"]:
                        st.info(f"**[{tenant_id}]** {content}")

# Chat input at the bottom
if prompt := st.chat_input("Ask anything about your tenant's documents..."):
    messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        with st.spinner("Searching pgvector with RLS & generating answer..."):
            if mode.startswith("Unsafe"):
                chunks = retrieve_unsafe(prompt, k=3)
            elif "tenant_alpha" in mode:
                chunks = retrieve_rls("tenant_alpha", prompt, k=3)
            elif "tenant_beta" in mode:
                chunks = retrieve_rls("tenant_beta", prompt, k=3)
            else:
                chunks = retrieve_rls(None, prompt, k=3)

            answer = generate_answer(prompt, chunks)

        st.markdown(answer)
        with st.expander(f"Retrieved DB Chunks ({len(chunks)})"):
            if not chunks:
                st.warning("0 rows returned (blocked by RESTRICTIVE fail-closed RLS policy).")
            else:
                for tenant_id, content in chunks:
                    st.info(f"**[{tenant_id}]** {content}")

    messages.append({"role": "assistant", "content": answer, "chunks": chunks})
