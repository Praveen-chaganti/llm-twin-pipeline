"""Data models for collected documents."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class ContentType(str, Enum):
    ARTICLE = "article"
    POST = "post"
    CODE = "code"


class RawDocument(BaseModel):
    """Raw document as ingested from a data source."""

    source: str  # medium, substack, linkedin, github
    source_id: str  # unique ID from the source
    url: str
    title: str = ""
    content: str = ""
    author: str = ""
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    crawled_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_mongo(self) -> dict:
        d = self.model_dump()
        d["_id"] = f"{self.source}:{self.source_id}"
        return d


class ProcessedDocument(BaseModel):
    """Document after ETL cleaning and normalization."""

    id: str
    source: str
    url: str
    title: str
    content: str
    content_type: ContentType
    author: str = ""
    tags: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    char_count: int = 0
    word_count: int = 0
    processed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CDCEvent(BaseModel):
    """Change Data Capture event from MongoDB."""

    operation: str  # insert, update, delete
    collection: str
    document_id: str
    document: Optional[dict] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
