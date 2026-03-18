"""Build fine-tuning dataset from MongoDB + Qdrant."""

from __future__ import annotations
from datasets import Dataset
from retrieval.clients.qdrant_retrieval import TrainingRetrievalClient
from retrieval.prompt_layer.data_to_prompt import DataToPromptLayer
from enrichment.metadata_enricher import MetadataEnricher
from utils.db import MongoDBClient
from utils.logger import get_logger

log = get_logger(__name__)

COLLECTION = "processed_documents"


class DatasetBuilder:
    """Build a HuggingFace Dataset for fine-tuning."""

    def __init__(self):
        self.mongo = MongoDBClient()
        self.retrieval = TrainingRetrievalClient()
        self.prompt_layer = DataToPromptLayer()
        self.enricher = MetadataEnricher()

    def build(self, limit: int = 5000) -> Dataset:
        """Query MongoDB, retrieve context from Qdrant, and build prompts."""
        docs = self.mongo.find(COLLECTION, {}, limit=limit)
        log.info(f"Building dataset from {len(docs)} documents")

        records = []
        for doc in docs:
            title = doc.get("title", "")
            content = doc.get("content", "")
            content_type = doc.get("content_type", "article")

            if not content or len(content) < 100:
                continue

            # Retrieve context from Qdrant
            context = self.retrieval.get_training_context(title or content[:200])

            # Build prompt
            prompt = self.prompt_layer.build_training_prompt(
                context=context,
                topic=title,
                response=content,
                content_type=content_type,
            )

            # Enrich with metadata
            prompt = self.enricher.enrich(prompt, {
                "author": doc.get("author", ""),
                "source": doc.get("source", ""),
                "content_type": content_type,
                "tags": doc.get("tags", []),
            })

            records.append({"text": prompt})

        dataset = Dataset.from_list(records)
        log.info(f"Dataset built: {len(dataset)} samples")
        return dataset
