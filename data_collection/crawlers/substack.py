"""Substack newsletter crawler."""

from __future__ import annotations
import hashlib
import requests
from bs4 import BeautifulSoup
from data_collection.crawlers.base import BaseCrawler
from data_collection.models import RawDocument
from utils.logger import get_logger

log = get_logger(__name__)


class SubstackCrawler(BaseCrawler):
    source_name = "substack"

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (compatible; LLMTwinBot/1.0)"
        })

    def crawl(self, publication: str, limit: int = 50) -> list[RawDocument]:
        """Crawl Substack posts via the API endpoint."""
        api_url = f"https://{publication}.substack.com/api/v1/posts?limit={limit}"
        documents = []

        try:
            resp = self.session.get(api_url, timeout=30)
            resp.raise_for_status()
            posts = resp.json()

            for post in posts[:limit]:
                body_html = post.get("body_html", "")
                content = BeautifulSoup(body_html, "html.parser").get_text(
                    separator="\n", strip=True
                ) if body_html else post.get("subtitle", "")

                doc = RawDocument(
                    source=self.source_name,
                    source_id=str(post.get("id", "")),
                    url=post.get("canonical_url", ""),
                    title=post.get("title", ""),
                    content=content,
                    author=post.get("publishedBylines", [{}])[0].get("name", "")
                           if post.get("publishedBylines") else "",
                    tags=[post.get("type", "newsletter")],
                    metadata={
                        "publication": publication,
                        "post_date": post.get("post_date", ""),
                        "reaction_count": post.get("reaction_count", 0),
                    },
                )
                documents.append(doc)

        except Exception as e:
            log.error(f"Substack crawl error for {publication}: {e}")

        self._log_result(len(documents), publication)
        return documents
