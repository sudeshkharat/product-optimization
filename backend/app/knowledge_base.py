"""
RAG knowledge base for the chatbot.

Loads two source files:
  - Final_Cleaned_Guide.pdf   — eBay optimization guide
  - ebay_knowledge_base.txt   — eBay rules, best practices, policies

Both are chunked and indexed into a FAISS vector store using the same
bge-small-en-v1.5 embeddings already used for category matching.
Built once at startup; search is instant at query time.
"""

import logging
from pathlib import Path
from typing import Optional

from .config import KB_GUIDE_PDF, KB_EBAY_TXT, EMBEDDING_MODEL, KB_FAISS_CACHE

log = logging.getLogger(__name__)

# Singleton — built once on startup
_kb_index = None  # FAISS instance, lazy typed to avoid heavy import at module level


def build_knowledge_base(embeddings) -> Optional[object]:
    """
    Load PDF + TXT, split into chunks, build FAISS index.
    Accepts the shared embeddings model to avoid loading it twice.
    """
    from langchain_community.document_loaders import PyPDFLoader, TextLoader
    from langchain_community.vectorstores import FAISS
    from langchain_text_splitters import RecursiveCharacterTextSplitter
    docs = []

    # ── Load PDF ──────────────────────────────────────────────────────────────
    if Path(KB_GUIDE_PDF).exists():
        try:
            loader = PyPDFLoader(str(KB_GUIDE_PDF))
            pdf_docs = loader.load()
            for d in pdf_docs:
                d.metadata["source"] = "Final_Cleaned_Guide"
            docs.extend(pdf_docs)
            log.info(f"Knowledge base: loaded {len(pdf_docs)} pages from PDF")
        except Exception as e:
            log.warning(f"Knowledge base: could not load PDF — {e}")
    else:
        log.warning(f"Knowledge base: PDF not found at {KB_GUIDE_PDF}")

    # ── Load TXT ──────────────────────────────────────────────────────────────
    if Path(KB_EBAY_TXT).exists():
        try:
            loader = TextLoader(str(KB_EBAY_TXT), encoding="utf-8")
            txt_docs = loader.load()
            for d in txt_docs:
                d.metadata["source"] = "ebay_knowledge_base"
            docs.extend(txt_docs)
            log.info(f"Knowledge base: loaded {len(txt_docs)} doc(s) from TXT")
        except Exception as e:
            log.warning(f"Knowledge base: could not load TXT — {e}")
    else:
        log.warning(f"Knowledge base: TXT not found at {KB_EBAY_TXT}")

    if not docs:
        log.error("Knowledge base: no documents loaded — chatbot RAG will be unavailable")
        return None

    # ── Split into chunks ─────────────────────────────────────────────────────
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=600,        # ~150 words per chunk — enough context, not too noisy
        chunk_overlap=80,      # overlap keeps context across chunk boundaries
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks = splitter.split_documents(docs)
    log.info(f"Knowledge base: {len(chunks)} chunks ready for indexing")

    # ── Build FAISS index ─────────────────────────────────────────────────────
    index = FAISS.from_documents(chunks, embeddings)
    log.info("Knowledge base: FAISS index built successfully")
    return index


def init_knowledge_base(embeddings):
    """Called once from pipeline.startup_resources(). Loads from disk cache if available."""
    global _kb_index
    from langchain_community.vectorstores import FAISS
    from pathlib import Path
    cache = Path(str(KB_FAISS_CACHE))
    if cache.exists():
        try:
            _kb_index = FAISS.load_local(str(cache), embeddings, allow_dangerous_deserialization=True)
            log.info("Knowledge base: loaded from disk cache")
            return
        except Exception as e:
            log.warning(f"Knowledge base: cache load failed ({e}), rebuilding...")

    _kb_index = build_knowledge_base(embeddings)
    if _kb_index is not None:
        try:
            _kb_index.save_local(str(cache))
            log.info("Knowledge base: index saved to disk cache")
        except Exception as e:
            log.warning(f"Knowledge base: could not save cache — {e}")


def search_knowledge(query: str, k: int = 4) -> str:
    """
    Retrieve top-k relevant chunks for a query.
    Returns formatted string ready to be injected into LLM context.
    """
    if _kb_index is None:
        return "Knowledge base not available."

    results = _kb_index.similarity_search(query, k=k)
    if not results:
        return "No relevant information found in the knowledge base."

    parts = []
    for i, doc in enumerate(results, 1):
        source = doc.metadata.get("source", "unknown")
        parts.append(f"[{i}] Source: {source}\n{doc.page_content.strip()}")

    return "\n\n---\n\n".join(parts)
