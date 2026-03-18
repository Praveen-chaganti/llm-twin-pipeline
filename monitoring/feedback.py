"""Feedback collection and monitoring integration."""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional

from utils.db import MongoDBClient
from utils.logger import get_logger

log = get_logger(__name__)

FEEDBACK_COLLECTION = "feedback"


class FeedbackCollector:
    """Collect human and automated feedback on generated content."""

    def __init__(self):
        self.mongo = MongoDBClient()

    def log_feedback(
        self,
        request_id: str,
        rating: int,  # 1-5
        feedback_type: str = "human",  # human, automated
        comment: str = "",
        metadata: dict | None = None,
    ) -> str:
        """Store feedback entry."""
        entry = {
            "request_id": request_id,
            "rating": rating,
            "feedback_type": feedback_type,
            "comment": comment,
            "metadata": metadata or {},
            "created_at": datetime.now(timezone.utc),
        }
        doc_id = self.mongo.insert_one(FEEDBACK_COLLECTION, entry)
        log.info(f"Feedback logged: {feedback_type} rating={rating} for {request_id}")
        return doc_id

    def get_feedback_summary(self, limit: int = 1000) -> dict:
        """Aggregate feedback metrics."""
        entries = self.mongo.find(FEEDBACK_COLLECTION, {}, limit=limit)
        if not entries:
            return {"count": 0, "avg_rating": 0.0}

        ratings = [e.get("rating", 0) for e in entries]
        return {
            "count": len(entries),
            "avg_rating": sum(ratings) / len(ratings),
            "human_count": sum(1 for e in entries if e.get("feedback_type") == "human"),
            "automated_count": sum(1 for e in entries if e.get("feedback_type") == "automated"),
            "low_rating_count": sum(1 for r in ratings if r <= 2),
        }

    def get_low_quality_samples(self, threshold: int = 2, limit: int = 100) -> list[dict]:
        """Retrieve low-rated samples for retraining."""
        return self.mongo.find(
            FEEDBACK_COLLECTION,
            {"rating": {"$lte": threshold}},
            limit=limit,
        )
