"""LinkedIn post crawler (via exported data or public profiles)."""

from __future__ import annotations
import csv
import hashlib
from pathlib import Path
from data_collection.crawlers.base import BaseCrawler
from data_collection.models import RawDocument
from utils.logger import get_logger

log = get_logger(__name__)


class LinkedInCrawler(BaseCrawler):
    """
    LinkedIn doesn't offer a public scraping-friendly API.
    This crawler reads from LinkedIn data export CSVs or a custom JSON feed.
    """

    source_name = "linkedin"

    def crawl(self, export_path: str, limit: int = 500) -> list[RawDocument]:
        """Parse LinkedIn data export (Shares.csv or Posts/)."""
        path = Path(export_path)
        documents = []

        if path.suffix == ".csv":
            documents = self._parse_csv(path, limit)
        elif path.is_dir():
            for csv_file in sorted(path.glob("*.csv"))[:limit]:
                documents.extend(self._parse_csv(csv_file, limit - len(documents)))
        else:
            log.warning(f"Unsupported LinkedIn export format: {path}")

        self._log_result(len(documents), export_path)
        return documents

    def _parse_csv(self, csv_path: Path, limit: int) -> list[RawDocument]:
        docs = []
        try:
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for i, row in enumerate(reader):
                    if i >= limit:
                        break
                    content = row.get("ShareCommentary", row.get("Content", ""))
                    url = row.get("ShareLink", row.get("Url", ""))
                    if not content.strip():
                        continue
                    docs.append(
                        RawDocument(
                            source=self.source_name,
                            source_id=hashlib.sha256(
                                f"{url}{content[:50]}".encode()
                            ).hexdigest()[:16],
                            url=url,
                            title=content[:80],
                            content=content,
                            author=row.get("Author", ""),
                            tags=["linkedin-post"],
                            metadata={"date": row.get("Date", "")},
                        )
                    )
        except Exception as e:
            log.error(f"LinkedIn CSV parse error: {e}")
        return docs
