"""ETL pipeline: clean, normalize, and store documents in MongoDB."""

from __future__ import annotations
import re
from datetime import datetime, timezone
from data_collection.models import RawDocument, ProcessedDocument, ContentType
from utils.db import MongoDBClient
from utils.logger import get_logger

log = get_logger(__name__)

COLLECTION_RAW = "raw_documents"
COLLECTION_PROCESSED = "processed_documents"


class ETLPipeline:
    """Extract → Transform → Load pipeline for crawled documents."""

    def __init__(self):
        self.mongo = MongoDBClient()

    # ── Extract ──────────────────────────────────────────────

    def extract(self, documents: list[RawDocument]) -> list[RawDocument]:
        """Store raw documents and return them for processing."""
        if not documents:
            return []
        mongo_docs = [doc.to_mongo() for doc in documents]
        for md in mongo_docs:
            self.mongo.db[COLLECTION_RAW].update_one(
                {"_id": md["_id"]}, {"$set": md}, upsert=True
            )
        log.info(f"Extracted {len(documents)} raw documents")
        return documents

    # ── Transform ────────────────────────────────────────────

    def transform(self, documents: list[RawDocument]) -> list[ProcessedDocument]:
        """Clean and normalize documents."""
        processed = []
        for doc in documents:
            content = self._clean_text(doc.content)
            if len(content) < 50:
                continue
            content_type = self._classify_type(doc)
            processed.append(
                ProcessedDocument(
                    id=f"{doc.source}:{doc.source_id}",
                    source=doc.source,
                    url=doc.url,
                    title=self._clean_text(doc.title),
                    content=content,
                    content_type=content_type,
                    author=doc.author,
                    tags=doc.tags,
                    metadata=doc.metadata,
                    char_count=len(content),
                    word_count=len(content.split()),
                )
            )
        log.info(f"Transformed {len(processed)} / {len(documents)} documents")
        return processed

    # ── Load ─────────────────────────────────────────────────

    def load(self, documents: list[ProcessedDocument]) -> int:
        """Upsert processed documents into MongoDB."""
        count = 0
        for doc in documents:
            d = doc.model_dump()
            d["_id"] = doc.id
            self.mongo.db[COLLECTION_PROCESSED].update_one(
                {"_id": d["_id"]}, {"$set": d}, upsert=True
            )
            count += 1
        log.info(f"Loaded {count} processed documents into MongoDB")
        return count

    # ── Full pipeline ────────────────────────────────────────

    def run(self, documents: list[RawDocument]) -> int:
        raw = self.extract(documents)
        processed = self.transform(raw)
        return self.load(processed)

    # ── Helpers ──────────────────────────────────────────────

    @staticmethod
    def _clean_text(text: str) -> str:
        text = re.sub(r"<[^>]+>", "", text)           # strip HTML
        text = re.sub(r"\s+", " ", text)              # collapse whitespace
        text = re.sub(r"[\x00-\x08\x0b-\x0c\x0e-\x1f]", "", text)  # control chars
        return text.strip()

    @staticmethod
    def _classify_type(doc: RawDocument) -> ContentType:
        if doc.source == "github":
            return ContentType.CODE
        if doc.source == "linkedin":
            return ContentType.POST
        if doc.metadata.get("file_type") == "code":
            return ContentType.CODE
        return ContentType.ARTICLE
