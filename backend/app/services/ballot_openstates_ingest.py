"""One-time/periodic ingestion: pulls CA state legislation from OpenStates,
chunks it at section boundaries, embeds each chunk locally with
sentence-transformers, and upserts into both Pinecone (for semantic
retrieval) and the BallotMeasure SQLite table (for listing/filtering).

Run manually — not triggered on backend startup, since it spends OpenStates
API calls and Pinecone writes:

    cd backend && source venv/bin/activate
    python -m app.services.ballot_openstates_ingest --state CA --max-bills 100
"""

import argparse
import asyncio
import re

import httpx
from sqlmodel import Session

from app.core.config import Settings, get_settings
from app.core.database import engine
from app.schemas.ballot_measure import BallotMeasure

_SECTION_RE = re.compile(r"(?=^SEC(?:TION)?\.?\s+\d+\.)", re.MULTILINE | re.IGNORECASE)


def chunk_bill_text(text: str, min_tokens: int = 100, max_tokens: int = 800, overlap: int = 100) -> list[str]:
    """Split at SECTION/SEC. boundaries; further split any section over
    max_tokens words with overlap-token overlap; drop chunks under
    min_tokens words (usually boilerplate headers). Token count
    approximated as whitespace-split word count."""
    sections = [s.strip() for s in _SECTION_RE.split(text) if s.strip()]
    if not sections:
        sections = [text.strip()]

    chunks: list[str] = []
    for section in sections:
        words = section.split()
        if len(words) <= max_tokens:
            if len(words) >= min_tokens:
                chunks.append(section)
            continue
        start = 0
        while start < len(words):
            end = min(start + max_tokens, len(words))
            piece = " ".join(words[start:end])
            if len(piece.split()) >= min_tokens:
                chunks.append(piece)
            if end == len(words):
                break
            start = end - overlap

    return chunks or [text.strip()]


def _category_for_bill(subjects: list[str]) -> str:
    subject_text = " ".join(subjects).lower()
    mapping = {
        "housing": ["housing", "rent", "tenant"],
        "education": ["education", "school"],
        "transportation": ["transportation", "transit"],
        "public_safety": ["public safety", "crime", "police"],
        "environment": ["environment", "climate", "energy"],
        "healthcare": ["health"],
        "economy": ["labor", "commerce", "business"],
    }
    for category, keywords in mapping.items():
        if any(kw in subject_text for kw in keywords):
            return category
    return "other"


async def ingest_state(state: str, session: Session, settings: Settings, max_bills: int = 100) -> int:
    from pinecone import Pinecone
    from sentence_transformers import SentenceTransformer

    pc = Pinecone(api_key=settings.pinecone_api_key)
    index = pc.Index(host=settings.pinecone_host)
    model = SentenceTransformer(settings.pinecone_embedding_model)

    ingested = 0
    async with httpx.AsyncClient(base_url=settings.openstates_api_base_url, timeout=30.0) as client:
        response = await client.get(
            "/bills",
            params={"jurisdiction": state, "per_page": max_bills, "include": "abstracts"},
            headers={"X-API-KEY": settings.openstates_api_key},
        )
        response.raise_for_status()
        results = response.json().get("results", [])

        for bill in results:
            measure_id = f"{state.lower()}-{bill['identifier'].lower().replace(' ', '-')}"
            title = bill.get("title", "")
            abstracts = bill.get("abstracts") or []
            full_text = abstracts[0]["abstract"] if abstracts else title
            category = _category_for_bill(bill.get("subject", []))

            session.merge(
                BallotMeasure(
                    id=measure_id,
                    title=title,
                    summary=full_text[:400],
                    full_text=full_text,
                    category=category,
                    state=state,
                    jurisdiction="state",
                    source_url=bill.get("openstates_url", ""),
                )
            )

            chunks = chunk_bill_text(full_text)
            if chunks:
                embeddings = model.encode(chunks, normalize_embeddings=True, batch_size=32).tolist()
                index.upsert(
                    vectors=[
                        {
                            "id": f"{measure_id}-{i}",
                            "values": emb,
                            "metadata": {
                                "text": chunk,
                                "source_url": bill.get("openstates_url", ""),
                                "state": state,
                                "category": category,
                                "measure_id": measure_id,
                            },
                        }
                        for i, (chunk, emb) in enumerate(zip(chunks, embeddings))
                    ]
                )
            ingested += 1

        session.commit()

    return ingested


def _main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", default="CA")
    parser.add_argument("--max-bills", type=int, default=100)
    args = parser.parse_args()

    settings = get_settings()
    with Session(engine) as session:
        count = asyncio.run(ingest_state(args.state, session, settings, max_bills=args.max_bills))
    print(f"Ingested {count} bills for {args.state}")


if __name__ == "__main__":
    _main()
