"""Data-to-Prompt layer: construct prompts from retrieved data."""

from __future__ import annotations
from typing import Optional


SYSTEM_TEMPLATE = """You are an AI writing assistant that generates content in the style of a specific author.
Use the provided context to match the author's tone, vocabulary, and style.
Always produce original, high-quality content."""

TRAINING_TEMPLATE = """### System:
{system}

### Context:
{context}

### Instruction:
Write a {content_type} about: {topic}

### Response:
{response}"""

INFERENCE_TEMPLATE = """### System:
{system}

### Context:
{context}

### Instruction:
Write a {content_type} about: {topic}

### Response:
"""


class DataToPromptLayer:
    """Convert retrieved data + metadata into structured prompts."""

    def __init__(self, system_prompt: str = SYSTEM_TEMPLATE):
        self.system_prompt = system_prompt

    def build_training_prompt(
        self,
        context: str,
        topic: str,
        response: str,
        content_type: str = "article",
    ) -> str:
        return TRAINING_TEMPLATE.format(
            system=self.system_prompt,
            context=context,
            content_type=content_type,
            topic=topic,
            response=response,
        )

    def build_inference_prompt(
        self,
        context: str,
        topic: str,
        content_type: str = "article",
    ) -> str:
        return INFERENCE_TEMPLATE.format(
            system=self.system_prompt,
            context=context,
            content_type=content_type,
            topic=topic,
        )
