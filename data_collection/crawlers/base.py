"""Base crawler interface."""

from __future__ import annotations
from abc import ABC, abstractmethod
from data_collection.models import RawDocument
from utils.logger import get_logger

log = get_logger(__name__)


class BaseCrawler(ABC):
    """Abstract base for all source crawlers."""

    source_name: str = "unknown"

    @abstractmethod
    def crawl(self, target: str, limit: int = 50) -> list[RawDocument]:
        """Crawl a target (username, URL, repo, etc.) and return raw documents."""
        ...

    def _log_result(self, count: int, target: str):
        log.info(f"[{self.source_name}] Crawled {count} documents from {target}")
