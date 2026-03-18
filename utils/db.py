"""Database client wrappers for MongoDB and Qdrant."""

from __future__ import annotations

from typing import Any, Optional
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    PointStruct,
    VectorParams,
    Filter,
    FieldCondition,
    MatchValue,
)

from config.settings import settings
from utils.logger import get_logger

log = get_logger(__name__)


# ─── MongoDB ─────────────────────────────────────────────────────────────────


class MongoDBClient:
    """Singleton wrapper around PyMongo."""

    _instance: Optional[MongoDBClient] = None
    _client: Optional[MongoClient] = None
    _db: Optional[Database] = None

    def __new__(cls) -> MongoDBClient:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._client = MongoClient(settings.mongo_uri)
            cls._db = cls._client[settings.mongo_db_name]
            log.info(f"Connected to MongoDB: {settings.mongo_db_name}")
        return cls._instance

    @property
    def db(self) -> Database:
        return self._db

    def get_collection(self, name: str) -> Collection:
        return self._db[name]

    def insert_one(self, collection: str, document: dict) -> str:
        result = self._db[collection].insert_one(document)
        return str(result.inserted_id)

    def insert_many(self, collection: str, documents: list[dict]) -> list[str]:
        result = self._db[collection].insert_many(documents)
        return [str(id_) for id_ in result.inserted_ids]

    def find(self, collection: str, query: dict, limit: int = 100) -> list[dict]:
        return list(self._db[collection].find(query).limit(limit))

    def find_one(self, collection: str, query: dict) -> Optional[dict]:
        return self._db[collection].find_one(query)

    def update_one(self, collection: str, query: dict, update: dict) -> int:
        result = self._db[collection].update_one(query, {"$set": update})
        return result.modified_count

    def delete_many(self, collection: str, query: dict) -> int:
        result = self._db[collection].delete_many(query)
        return result.deleted_count

    def watch(self, collection: str, pipeline: list[dict] | None = None):
        """Return a change stream cursor (CDC)."""
        col = self._db[collection]
        return col.watch(pipeline=pipeline or [], full_document="updateLookup")

    def close(self):
        if self._client:
            self._client.close()
            log.info("MongoDB connection closed")


# ─── Qdrant ──────────────────────────────────────────────────────────────────


class QdrantDB:
    """Singleton wrapper around the Qdrant vector database."""

    _instance: Optional[QdrantDB] = None
    _client: Optional[QdrantClient] = None

    def __new__(cls) -> QdrantDB:
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._client = QdrantClient(
                host=settings.qdrant_host,
                port=settings.qdrant_port,
                api_key=settings.qdrant_api_key or None,
            )
            log.info(f"Connected to Qdrant: {settings.qdrant_host}:{settings.qdrant_port}")
        return cls._instance

    @property
    def client(self) -> QdrantClient:
        return self._client

    def ensure_collection(self, name: str | None = None, dim: int | None = None):
        """Create collection if it doesn't exist."""
        col = name or settings.qdrant_collection_name
        dim = dim or settings.embedding_dim
        collections = [c.name for c in self._client.get_collections().collections]
        if col not in collections:
            self._client.create_collection(
                collection_name=col,
                vectors_config=VectorParams(size=dim, distance=Distance.COSINE),
            )
            log.info(f"Created Qdrant collection: {col} (dim={dim})")
        return col

    def upsert(
        self,
        points: list[PointStruct],
        collection: str | None = None,
    ):
        col = collection or settings.qdrant_collection_name
        self._client.upsert(collection_name=col, points=points)
        log.debug(f"Upserted {len(points)} points into {col}")

    def search(
        self,
        query_vector: list[float],
        limit: int = 5,
        content_type: str | None = None,
        collection: str | None = None,
    ) -> list[dict]:
        col = collection or settings.qdrant_collection_name
        query_filter = None
        if content_type:
            query_filter = Filter(
                must=[FieldCondition(key="content_type", match=MatchValue(value=content_type))]
            )
        results = self._client.search(
            collection_name=col,
            query_vector=query_vector,
            limit=limit,
            query_filter=query_filter,
        )
        return [
            {
                "id": str(r.id),
                "score": r.score,
                "payload": r.payload,
            }
            for r in results
        ]

    def count(self, collection: str | None = None) -> int:
        col = collection or settings.qdrant_collection_name
        return self._client.count(collection_name=col).count
