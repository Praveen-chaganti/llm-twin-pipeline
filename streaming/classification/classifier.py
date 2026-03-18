"""Content type classifier for ingested documents."""

from __future__ import annotations
import re
from data_collection.models import ContentType


CODE_PATTERNS = [
    r"def\s+\w+\s*\(",
    r"class\s+\w+",
    r"import\s+\w+",
    r"function\s+\w+",
    r"const\s+\w+\s*=",
    r"#include\s*<",
]


def classify_content(text: str, source: str = "") -> ContentType:
    """Classify text into Article, Post, or Code."""
    if source == "github":
        return ContentType.CODE
    if source == "linkedin":
        return ContentType.POST

    code_score = sum(1 for p in CODE_PATTERNS if re.search(p, text))
    if code_score >= 2:
        return ContentType.CODE

    word_count = len(text.split())
    if word_count < 300:
        return ContentType.POST

    return ContentType.ARTICLE
