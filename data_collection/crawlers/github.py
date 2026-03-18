"""GitHub repository & code crawler."""

from __future__ import annotations
import hashlib
import requests
from data_collection.crawlers.base import BaseCrawler
from data_collection.models import RawDocument
from utils.logger import get_logger

log = get_logger(__name__)

CODE_EXTENSIONS = {".py", ".js", ".ts", ".go", ".rs", ".java", ".md", ".txt"}


class GitHubCrawler(BaseCrawler):
    source_name = "github"

    def __init__(self, token: str = ""):
        self.session = requests.Session()
        headers = {"Accept": "application/vnd.github.v3+json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self.session.headers.update(headers)

    def crawl(self, username: str, limit: int = 50) -> list[RawDocument]:
        """Crawl a user's public repos: READMEs + top code files."""
        documents = []
        repos = self._get_repos(username, limit)

        for repo in repos:
            full_name = repo["full_name"]

            # README
            readme = self._get_readme(full_name)
            if readme:
                documents.append(
                    RawDocument(
                        source=self.source_name,
                        source_id=hashlib.sha256(
                            f"{full_name}/README".encode()
                        ).hexdigest()[:16],
                        url=f"https://github.com/{full_name}",
                        title=f"{repo['name']} — README",
                        content=readme,
                        author=username,
                        tags=repo.get("topics", []) + [repo.get("language", "")],
                        metadata={
                            "repo": full_name,
                            "stars": repo.get("stargazers_count", 0),
                            "file_type": "readme",
                        },
                    )
                )

            # Top-level code files
            tree = self._get_tree(full_name)
            for item in tree[:10]:
                path = item.get("path", "")
                ext = "." + path.rsplit(".", 1)[-1] if "." in path else ""
                if ext not in CODE_EXTENSIONS or item.get("size", 0) > 50_000:
                    continue
                content = self._get_file(full_name, path)
                if content:
                    documents.append(
                        RawDocument(
                            source=self.source_name,
                            source_id=hashlib.sha256(
                                f"{full_name}/{path}".encode()
                            ).hexdigest()[:16],
                            url=f"https://github.com/{full_name}/blob/main/{path}",
                            title=f"{repo['name']}/{path}",
                            content=content,
                            author=username,
                            tags=[ext.strip(".")],
                            metadata={
                                "repo": full_name,
                                "file_path": path,
                                "file_type": "code",
                            },
                        )
                    )

        self._log_result(len(documents), username)
        return documents

    def _get_repos(self, username: str, limit: int) -> list[dict]:
        url = f"https://api.github.com/users/{username}/repos"
        params = {"sort": "updated", "per_page": min(limit, 100)}
        try:
            resp = self.session.get(url, params=params, timeout=15)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            log.error(f"GitHub repos error: {e}")
            return []

    def _get_readme(self, full_name: str) -> str:
        url = f"https://api.github.com/repos/{full_name}/readme"
        try:
            resp = self.session.get(url, headers={"Accept": "application/vnd.github.raw"}, timeout=15)
            if resp.status_code == 200:
                return resp.text
        except Exception:
            pass
        return ""

    def _get_tree(self, full_name: str) -> list[dict]:
        url = f"https://api.github.com/repos/{full_name}/git/trees/main"
        try:
            resp = self.session.get(url, timeout=15)
            if resp.status_code == 200:
                return resp.json().get("tree", [])
        except Exception:
            pass
        return []

    def _get_file(self, full_name: str, path: str) -> str:
        url = f"https://api.github.com/repos/{full_name}/contents/{path}"
        try:
            resp = self.session.get(url, headers={"Accept": "application/vnd.github.raw"}, timeout=15)
            if resp.status_code == 200:
                return resp.text
        except Exception:
            pass
        return ""
