from app.services.ballot_openstates_ingest import chunk_bill_text


def test_short_text_becomes_single_chunk():
    text = "SECTION 1. This is a short bill about housing."
    chunks = chunk_bill_text(text, min_tokens=1)
    assert len(chunks) == 1


def test_splits_at_section_boundaries():
    text = "SECTION 1. First part about housing.\n\nSECTION 2. Second part about transit."
    chunks = chunk_bill_text(text, min_tokens=1)
    assert len(chunks) == 2
    assert "housing" in chunks[0]
    assert "transit" in chunks[1]


def test_discards_boilerplate_shorter_than_minimum():
    text = "SECTION 1. Short.\n\nSECTION 2. " + ("This is a substantive section about housing policy. " * 30)
    chunks = chunk_bill_text(text, min_tokens=20)
    assert len(chunks) == 1
    assert "housing policy" in chunks[0]
