"""Tests for data models."""

from data_collection.models import RawDocument, ProcessedDocument, ContentType


def test_raw_document_to_mongo():
    doc = RawDocument(
        source="medium",
        source_id="abc123",
        url="https://medium.com/test",
        title="Test Article",
        content="This is test content.",
    )
    mongo = doc.to_mongo()
    assert mongo["_id"] == "medium:abc123"
    assert mongo["source"] == "medium"


def test_processed_document():
    doc = ProcessedDocument(
        id="medium:abc123",
        source="medium",
        url="https://medium.com/test",
        title="Test",
        content="Content here",
        content_type=ContentType.ARTICLE,
        char_count=12,
        word_count=2,
    )
    assert doc.content_type == ContentType.ARTICLE
    assert doc.word_count == 2
