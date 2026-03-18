# GitHub Crawler - Complete Explanation

## Overview

The **GitHub Crawler** is a component of the LLM Twin pipeline that automatically fetches and collects code and documentation from a GitHub user's public repositories. It's designed to extract your coding knowledge, styles, and documentation to fine-tune a personalized LLM.

---

## What Does It Do?

```
GitHub User Account
        ↓
Fetch all public repositories
        ↓
For each repository:
  ├─ Extract README.md
  ├─ Extract top-level code files (.py, .js, .ts, etc.)
  └─ Extract file metadata (stars, language, topics)
        ↓
Convert to structured documents
        ↓
Store in MongoDB
        ↓
Generate embeddings (Qdrant)
        ↓
Ready for fine-tuning
```

---

## How It Works - Step by Step

### 1. **Initialization**

```python
from data_collection.crawlers.github import GitHubCrawler

# Create crawler instance
crawler = GitHubCrawler(token="your_github_token")
```

**What happens:**
- Creates HTTP session with GitHub API headers
- Adds authentication token (optional, for higher rate limits)
- Sets API version (GitHub v3)

**Why it matters:**
- Authenticated requests: 5,000 requests/hour (vs 60 for unauthenticated)
- Allows access to private repos (if authorized)
- More reliable for large data collection

---

### 2. **Fetch User Repositories**

```python
def _get_repos(self, username: str, limit: int) -> list[dict]:
    url = f"https://api.github.com/users/{username}/repos"
    params = {"sort": "updated", "per_page": min(limit, 100)}
    resp = self.session.get(url, params=params, timeout=15)
    return resp.json()
```

**What it does:**
- Hits GitHub REST API endpoint: `/users/{username}/repos`
- Fetches the most recently updated repos
- Default limit: 30 repos (configurable)
- Returns up to 100 per page

**Data returned per repo:**
```json
{
  "id": 123456,
  "name": "my-awesome-project",
  "full_name": "username/my-awesome-project",
  "stargazers_count": 42,
  "language": "Python",
  "topics": ["machine-learning", "data-science"],
  "url": "https://api.github.com/repos/username/my-awesome-project"
}
```

---

### 3. **Extract README Files**

```python
def _get_readme(self, full_name: str) -> str:
    url = f"https://api.github.com/repos/{full_name}/readme"
    resp = self.session.get(url,
        headers={"Accept": "application/vnd.github.raw"},
        timeout=15)
    if resp.status_code == 200:
        return resp.text
    return ""
```

**What it does:**
- Fetches README.md from each repository
- Requests raw markdown content (not HTML)
- Returns empty string if README doesn't exist

**Why READMEs matter:**
- Documentation of your projects
- Your explanations and design philosophy
- Usage examples you've written
- Important for training model on your writing style

**Example document created:**
```
Title: "my-awesome-project — README"
Content: [Full README.md content]
URL: https://github.com/username/my-awesome-project
Metadata: {
  "repo": "username/my-awesome-project",
  "file_type": "readme",
  "stars": 42
}
```

---

### 4. **Extract Code Files**

```python
def _get_tree(self, full_name: str) -> list[dict]:
    url = f"https://api.github.com/repos/{full_name}/git/trees/main"
    resp = self.session.get(url, timeout=15)
    return resp.json().get("tree", [])

def _get_file(self, full_name: str, path: str) -> str:
    url = f"https://api.github.com/repos/{full_name}/contents/{path}"
    resp = self.session.get(url,
        headers={"Accept": "application/vnd.github.raw"},
        timeout=15)
    if resp.status_code == 200:
        return resp.text
    return ""
```

**What it does:**
- Gets file tree (directory structure) from main branch
- Filters for code files only
- Downloads top 10 code files from root directory

**File filtering logic:**

```python
CODE_EXTENSIONS = {".py", ".js", ".ts", ".go", ".rs", ".java", ".md", ".txt"}

for item in tree[:10]:  # First 10 files
    path = item.get("path", "")
    ext = "." + path.rsplit(".", 1)[-1] if "." in path else ""

    # Skip if:
    # 1. File extension not in CODE_EXTENSIONS
    # 2. File size > 50KB
    if ext not in CODE_EXTENSIONS or item.get("size", 0) > 50_000:
        continue

    # Download the file
    content = self._get_file(full_name, path)
```

**Why these filters:**
- **Supported languages**: Python, JavaScript, TypeScript, Go, Rust, Java, Markdown, Text
- **Top 10 files only**: Get the most important code (likely at root)
- **Size limit (50KB)**: Avoid huge files that don't fit context windows
- **Extension filter**: Ignore binaries, images, compiled files

**Example code files extracted:**
- `main.py`
- `setup.py`
- `utils.py`
- `config.json`
- `README.md` (from root)

---

### 5. **Create RawDocument Objects**

```python
documents.append(
    RawDocument(
        source="github",
        source_id=hashlib.sha256(f"{full_name}/README".encode()).hexdigest()[:16],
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
```

**RawDocument structure:**

| Field | Example | Purpose |
|-------|---------|---------|
| `source` | `"github"` | Identifies crawler source |
| `source_id` | `"a1b2c3d4e5f6g7h8"` | Unique ID (prevents duplicates) |
| `url` | `https://github.com/user/repo` | Original URL |
| `title` | `"my-project — README"` | Document title |
| `content` | `[Full README text]` | Actual content for training |
| `author` | `"username"` | GitHub username |
| `tags` | `["machine-learning", "python"]` | Topics + language |
| `metadata` | `{repo, stars, file_type}` | Additional context |
| `crawled_at` | `2025-02-24T22:00:00Z` | Timestamp |

---

### 6. **Process Through ETL Pipeline**

```python
from data_collection.etl.pipeline import ETLPipeline

etl = ETLPipeline()
crawler = GitHubCrawler()

docs = crawler.crawl("your-username", limit=30)
total = etl.run(docs)  # Process documents
```

**ETL (Extract-Transform-Load) does:**
1. **Extract**: Already done by crawler
2. **Transform**: Clean, normalize, validate
3. **Load**: Store in MongoDB + generate embeddings

**Output**: Documents ready for fine-tuning

---

## Complete Data Flow

```
GitHub API
    ↓
┌─────────────────────────────────────────┐
│ GitHubCrawler.crawl(username)           │
│                                         │
│ 1. _get_repos(username, limit=30)      │
│    ↓ Returns: [repo1, repo2, ...]      │
│                                         │
│ 2. For each repo:                      │
│    ├─ _get_readme(full_name)           │
│    │  ↓ Returns: README content         │
│    │  ↓ Create RawDocument              │
│    │                                    │
│    └─ _get_tree(full_name)             │
│       ↓ Returns: [file1, file2, ...]  │
│       ↓ For each file (limit 10):     │
│       │  - _get_file(full_name, path) │
│       │  - Create RawDocument          │
│       ↓                                │
│    ↓ Returns: List of RawDocuments    │
│                                         │
│ 3. Return all documents to caller       │
└─────────────────────────────────────────┘
    ↓
┌─────────────────────────────────────────┐
│ ETLPipeline.run(docs)                   │
│                                         │
│ - Clean & normalize                     │
│ - Validate quality                      │
│ - Store in MongoDB                      │
│ - Generate embeddings (Qdrant)         │
└─────────────────────────────────────────┘
    ↓
MongoDB + Qdrant
(Ready for fine-tuning)
```

---

## Example Usage

### Basic Usage

```python
from data_collection.crawlers.github import GitHubCrawler

# Create crawler
crawler = GitHubCrawler(token="ghp_your_token_here")

# Crawl a user's repos
documents = crawler.crawl(username="torvalds", limit=10)

# Each document is ready for processing
for doc in documents:
    print(f"Title: {doc.title}")
    print(f"URL: {doc.url}")
    print(f"Content length: {len(doc.content)} chars")
    print(f"Tags: {doc.tags}")
    print("---")
```

### With ETL Pipeline

```python
from data_collection.crawlers.github import GitHubCrawler
from data_collection.etl.pipeline import ETLPipeline

crawler = GitHubCrawler()
etl = ETLPipeline()

# Crawl and process
raw_docs = crawler.crawl("your-username", limit=30)
processed_count = etl.run(raw_docs)

print(f"Processed {processed_count} documents")
```

### In Scripts

```bash
# Run from command line
python -m scripts.run_collection

# This uses GitHubCrawler configured with:
# username: "your-github-username"
# limit: 30 repos
```

---

## What Gets Collected

### Example: Single Repository

**Input:** GitHub username `torvalds`

**Output - README Document:**
```
Title: "linux — README"
Source: github
Author: torvalds
URL: https://github.com/torvalds/linux
Content: [Full README.md of Linux kernel]
Tags: ["kernel", "c"]
Metadata: {
  "repo": "torvalds/linux",
  "stars": 150000,
  "file_type": "readme"
}
```

**Output - Code Documents (up to 10 files):**
```
Title: "linux/Documentation/admin-guide/README"
Content: [File contents]
Tags: ["md"]
Metadata: {
  "repo": "torvalds/linux",
  "file_path": "Documentation/admin-guide/README",
  "file_type": "code"
}

Title: "linux/Makefile"
Content: [Makefile contents]
Tags: ["makefile"]
...
```

---

## GitHub API Rate Limits

### Without Authentication
- **Limit**: 60 requests/hour
- **Problem**: Can only fetch ~6 repositories before hitting limit

### With Token (Recommended)
- **Limit**: 5,000 requests/hour
- **Allows**: ~500 repositories per hour
- **How to get**: [Personal Access Token](https://github.com/settings/tokens)

```python
# Use token
crawler = GitHubCrawler(token="ghp_your_token_here")
```

---

## Error Handling

The crawler handles errors gracefully:

```python
def _get_repos(self, username: str, limit: int) -> list[dict]:
    try:
        resp = self.session.get(url, params=params, timeout=15)
        resp.raise_for_status()
        return resp.json()
    except Exception as e:
        log.error(f"GitHub repos error: {e}")
        return []  # Return empty list on error

def _get_readme(self, full_name: str) -> str:
    try:
        resp = self.session.get(url, ...)
        if resp.status_code == 200:
            return resp.text
    except Exception:
        pass
    return ""  # Return empty string on error
```

**Handles:**
- Network timeouts (15 second timeout)
- Rate limiting (429 responses)
- Missing files (404 responses)
- Invalid UTF-8 (malformed files)
- API errors (5xx responses)

---

## What Makes Good GitHub Data

### ✅ Good Repositories for Training

- **Diverse code files** (mix of types: config, main, utils)
- **Comprehensive READMEs** (explains project & usage)
- **Well-documented code** (comments, docstrings)
- **Multiple repos** (shows different aspects of knowledge)
- **Topics assigned** (helps tag documents)

### ❌ Poor Repositories for Training

- **Empty repos** (no README, no code)
- **Forked repos** (copy of someone else's code)
- **Generated code** (scaffolding, boilerplate)
- **Huge files** (>50KB, skipped anyway)
- **Binary files** (not extracted)

---

## Performance Characteristics

| Metric | Value |
|--------|-------|
| Time per repo | ~2-5 seconds |
| Time for 30 repos | ~2-3 minutes |
| API requests per repo | 3-4 requests |
| Documents per repo | 1-11 (README + up to 10 code files) |
| Total documents (30 repos) | ~150-200 documents |
| Rate limit consumption | ~120 requests total |

---

## Security & Privacy

### Authentication

```python
# Safe way to use token
import os

token = os.getenv("GITHUB_TOKEN")  # From environment variable
crawler = GitHubCrawler(token=token)
```

**Do NOT:**
```python
# ❌ NEVER hardcode tokens
crawler = GitHubCrawler(token="ghp_your_token_here")

# ❌ NEVER commit to GitHub
# Use .env files or environment variables
```

### Public vs Private Repos

- **Default**: Fetches only PUBLIC repos
- **With token**: Can fetch private repos (if authorized)
- **Data privacy**: Ensures personal repos stay private

---

## Comparison with Other Crawlers

| Feature | GitHub | Medium | Substack | LinkedIn |
|---------|--------|--------|----------|----------|
| API Auth | Optional | No | No | CSV export |
| Rate Limit | 5000/hr | N/A | N/A | Manual |
| Content Type | Code + Docs | Articles | Posts | CSV |
| Text Quality | Code + prose | High | High | Low |
| Metadata | Stars, topics | Stats | Stats | N/A |
| Difficulty | Easy | Easy | Easy | Manual |

---

## Integration with Pipeline

```
1. Data Collection
   ↓
   GitHubCrawler extracts raw documents
   ↓
2. ETL Pipeline
   ├─ Cleaning (remove HTML, normalize)
   ├─ Validation (check quality)
   └─ Enrichment (add embeddings)
   ↓
3. Storage
   ├─ MongoDB (metadata + content)
   └─ Qdrant (embeddings for search)
   ↓
4. Fine-Tuning
   - Train on collected documents
   - Model learns your coding style
   ↓
5. Inference
   - Chat with personalized model
   - Understands your projects
```

---

## Troubleshooting

### Problem: "404 Not Found" for README

**Cause**: Repository doesn't have a README.md

**Solution**: Crawler handles this gracefully, just skips and moves to code files

### Problem: "API rate limit exceeded"

**Cause**: Too many requests without authentication

**Solution**: Use GitHub token
```python
crawler = GitHubCrawler(token="ghp_your_token")
```

### Problem: "Timeout on large repos"

**Cause**: Repository has huge files or slow API

**Solution**: Built-in 15-second timeout + 50KB file size limit

### Problem: "Empty documents returned"

**Cause**:
- Repository is truly empty
- All files filtered out (>50KB or wrong extension)
- README doesn't exist

**Solution**: Pick repositories with more content

---

## Advanced: Extending the Crawler

### Custom Code Extensions

```python
CODE_EXTENSIONS = {
    ".py", ".js", ".ts", ".go", ".rs", ".java", ".md", ".txt",
    ".rb", ".php", ".swift", ".kt", ".scala"  # Add more
}
```

### Custom File Selection

```python
def crawl(self, username: str, limit: int = 50) -> list[RawDocument]:
    documents = []
    repos = self._get_repos(username, limit)

    for repo in repos:
        # Custom logic here
        # E.g., only repos with >100 stars
        if repo.get("stargazers_count", 0) < 100:
            continue

        # Rest of crawling...
```

---

## Summary

**GitHub Crawler:**
- ✅ Fetches code and documentation from repositories
- ✅ Extracts READMEs and top code files
- ✅ Creates structured documents for training
- ✅ Integrates with MongoDB + Qdrant
- ✅ Designed for personalized LLM fine-tuning
- ✅ Handles errors gracefully
- ✅ Rate-limited and efficient

**Output:** Ready-to-train documents representing your GitHub knowledge and coding style.

---

*For more information, see [COMPLETE_GUIDE.md](./COMPLETE_GUIDE.md) → "Data Collection" section*
