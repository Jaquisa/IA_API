import streamlit as st

from rag import config, pipeline

st.set_page_config(page_title="RAG con pgvector + Gemini", layout="wide")
st.title("Código de Policía (Ley 1801 de 2016) - asistente RAG")
k = st.sidebar.slider("Fragmentos recuperados (top-k)", 1, 10, config.TOP_K)
st.sidebar.caption(f"Embeddings: {config.EMBED_MODEL} ({config.EMBED_DIM}d) | LLM: {config.GEN_MODEL}")
st.sidebar.caption(f"Chunk {config.CHUNK_SIZE} / overlap {config.CHUNK_OVERLAP} | umbral {config.MIN_SIMILARITY}")

q = st.text_input("Pregunta")
if q:
    with st.spinner("Buscando y generando..."):
        text, hits = pipeline.answer(q, k)
    st.subheader("Respuesta")
    st.write(text)
    st.subheader("Fragmentos recuperados")
    for i, h in enumerate(hits, 1):
        with st.expander(f"[{i}] {h.label} - similitud {h.similarity:.3f}"):
            st.write(h.content)
