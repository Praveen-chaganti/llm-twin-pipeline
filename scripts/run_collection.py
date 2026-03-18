"""Phase 1: Run data collection from all sources."""

from data_collection.crawlers.medium import MediumCrawler
from data_collection.crawlers.substack import SubstackCrawler
from data_collection.crawlers.github import GitHubCrawler
from data_collection.etl.pipeline import ETLPipeline
from utils.logger import get_logger

log = get_logger(__name__)

# Configure your targets here
TARGETS = {
    "medium": ["your-medium-username"],
    "substack": ["your-substack-publication"],
    "github": ["your-github-username"],
    # LinkedIn requires exported CSV — see LinkedInCrawler
}


def main():
    etl = ETLPipeline()
    total = 0

    # Medium
    crawler = MediumCrawler()
    for username in TARGETS.get("medium", []):
        docs = crawler.crawl(username, limit=100)
        total += etl.run(docs)

    # Substack
    crawler = SubstackCrawler()
    for pub in TARGETS.get("substack", []):
        docs = crawler.crawl(pub, limit=100)
        total += etl.run(docs)

    # GitHub
    crawler = GitHubCrawler()
    for username in TARGETS.get("github", []):
        docs = crawler.crawl(username, limit=30)
        total += etl.run(docs)

    log.info(f"Collection complete: {total} documents processed")


if __name__ == "__main__":
    main()
