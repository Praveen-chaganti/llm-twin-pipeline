"""Medium article crawler."""

from __future__ import annotations
import hashlib
import requests
from bs4 import BeautifulSoup
from data_collection.crawlers.base import BaseCrawler
from data_collection.models import RawDocument
from utils.logger import get_logger

log = get_logger(__name__)


class MediumCrawler(BaseCrawler):
    source_name = "medium"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (compatible; LLMTwinBot/1.0)"
        })

    def crawl(self, username: str, limit: int = 50) -> list[RawDocument]:
        """Crawl Medium articles for a given username via RSS feed."""
        feed_url = f"https://medium.com/feed/@{username}"
        documents = []

        try:
            resp = self.session.get(feed_url, timeout=30)
            resp.raise_for_status()
            soup = BeautifulSoup(resp.content, "html.parser")

            items = soup.find_all("item")[:limit]
            for item in items:
                title = item.find("title").text if item.find("title") else ""
                link = item.find("link").text if item.find("link") else ""
                content_tag = item.find("content:encoded") or item.find("description")
                content = ""
                if content_tag:
                    content_soup = BeautifulSoup(content_tag.text, "html.parser")
                    content = content_soup.get_text(separator="\n", strip=True)

                categories = [c.text for c in item.find_all("category")]

                doc = RawDocument(
                    source=self.source_name,
                    source_id=hashlib.sha256(link.encode()).hexdigest()[:16],
                    url=link,
                    title=title,
                    content=content,
                    author=username,
                    tags=categories,
                    metadata={"feed_url": feed_url},
                )
                documents.append(doc)

        except Exception as e:
            log.error(f"Medium crawl error for {username}: {e}")

        self._log_result(len(documents), username)
        return documents
