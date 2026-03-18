"""Sentence-transformer embedding service."""

from __future__ import annotations

from typing import Optional
from sentence_transformers import SentenceTransformer

from config.settings import settings
from utils.logger import get_logger

log = get_logger(__name__)


class EmbeddingService:
    """Generate vector embeddings for text chunks."""

    _instance: Optional[EmbeddingService] = None
    _model: Optional[SentenceTransformer] = None

    def __new__(cls) -> EmbeddingService:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            log.info(f"Loading embedding model: {settings.embedding_model}")
            cls._model = SentenceTransformer(settings.embedding_model)
            log.info("Embedding model loaded")
        return cls._instance

    def embed(self, texts: str | list[str]) -> list[list[float]]:
        """Return embeddings as list of float lists."""
        if isinstance(texts, str):
            texts = [texts]
        embeddings = self._model.encode(texts, show_progress_bar=False)
        return embeddings.tolist()

    def embed_single(self, text: str) -> list[float]:
        return self.embed(text)[0]

    @property
    def dim(self) -> int:
        return self._model.get_sentence_embedding_dimension()
