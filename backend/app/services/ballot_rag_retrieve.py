"""Semantic retrieval of legislation chunks from Pinecone for the ballot
explain pipeline. Ported from Candid's rag/retrieve.py — the one part of
Candid's retrieval code that already used valid Pinecone API calls
(index.query), unlike measures.py/explain.py's ChromaDB-style .get(where=...)
calls, which don't exist on Pinecone's client (see design spec)."""

from app.core.config import Settings

_index = None
_model = None


def _get_index(settings: Settings):
    global _index
    if _index is None:
        from pinecone import Pinecone

        pc = Pinecone(api_key=settings.pinecone_api_key)
        _index = pc.Index(host=settings.pinecone_host)
    return _index


def _get_model(settings: Settings):
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer

        _model = SentenceTransformer(settings.pinecone_embedding_model)
    return _model


def retrieve_chunks(query: str, state: str, settings: Settings, top_k: int = 8) -> list[dict]:
    try:
        index = _get_index(settings)
        model = _get_model(settings)
        embedding = model.encode(query[:2000]).tolist()

        res = index.query(
            vector=embedding,
            top_k=top_k,
            include_metadata=True,
            filter={"state": {"$eq": state}},
        )

        return [
            {
                "chunk_id": match.id,
                "chunk_text": (match.metadata or {}).get("text", ""),
                "source_url": (match.metadata or {}).get("source_url", ""),
                "state": (match.metadata or {}).get("state", ""),
                "category": (match.metadata or {}).get("category", ""),
                "measure_id": (match.metadata or {}).get("measure_id", ""),
                "score": match.score,
            }
            for match in res.matches
        ]
    except Exception:
        return []
