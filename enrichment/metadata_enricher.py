"""Metadata enrichment for prompts."""

from __future__ import annotations
from datetime import datetime, timezone


class MetadataEnricher:
    """Enrich prompts with structured metadata and context signals."""

    def enrich(self, prompt: str, metadata: dict) -> str:
        """Prepend structured metadata block to the prompt."""
        meta_block = self._build_metadata_block(metadata)
        return f"{meta_block}\n\n{prompt}"

    def _build_metadata_block(self, metadata: dict) -> str:
        lines = ["### Metadata:"]
        if metadata.get("author"):
            lines.append(f"- Author: {metadata['author']}")
        if metadata.get("source"):
            lines.append(f"- Source: {metadata['source']}")
        if metadata.get("content_type"):
            lines.append(f"- Type: {metadata['content_type']}")
        if metadata.get("tags"):
            lines.append(f"- Tags: {', '.join(metadata['tags'])}")
        if metadata.get("word_count"):
            lines.append(f"- Target length: ~{metadata['word_count']} words")
        lines.append(f"- Generated: {datetime.now(timezone.utc).isoformat()}")
        return "\n".join(lines)
