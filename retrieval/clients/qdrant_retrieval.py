"""Qdrant retrieval clients for training and inference."""

from __future__ import annotations
from typing import Optional
from utils.db import QdrantDB
from utils.embeddings import EmbeddingService
from utils.logger import get_logger

log = get_logger(__name__)


class QdrantRetrievalClient:
    """Query Qdrant for contextual information."""

    def __init__(self):
        self.qdrant = QdrantDB()
        self.embedder = EmbeddingService()

    def retrieve(
        self,
        query: str,
        limit: int = 5,
        content_type: Optional[str] = None,
    ) -> list[dict]:
        """Retrieve relevant documents by semantic similarity."""
        query_vector = self.embedder.embed_single(query)
        results = self.qdrant.search(
            query_vector=query_vector,
            limit=limit,
            content_type=content_type,
        )
        log.debug(f"Retrieved {len(results)} documents for query: {query[:80]}...")
        return results


class TrainingRetrievalClient(QdrantRetrievalClient):
    """Retrieval client optimized for fine-tuning prompt construction."""

    def get_training_context(self, query: str, limit: int = 3) -> str:
        results = self.retrieve(query, limit=limit)
        context_parts = []
        for r in results:
            payload = r.get("payload", {})
            context_parts.append(
                f"[{payload.get('content_type', 'unknown')}] "
                f"{payload.get('title', 'Untitled')}\n"
                f"{payload.get('content', '')[:1000]}"
            )
        return "\n\n---\n\n".join(context_parts)


class InferenceRetrievalClient(QdrantRetrievalClient):
    """Retrieval client optimized for RAG inference."""

    def get_rag_context(self, query: str, limit: int = 5) -> list[dict]:
        results = self.retrieve(query, limit=limit)
        return [
            {
                "title": r["payload"].get("title", ""),
                "content": r["payload"].get("content", "")[:2000],
                "source": r["payload"].get("source", ""),
                "score": r["score"],
            }
            for r in results
        ]
