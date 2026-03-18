"""Dataset preparation for fine-tuning the LLM."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from config import get_logger

logger = get_logger(__name__)


class DatasetBuilder:
    """Prepare datasets for fine-tuning from enriched training inputs."""

    def __init__(self, tokenizer=None, max_length: int = 2048):
        self.tokenizer = tokenizer
        self.max_length = max_length

    def from_enriched_inputs(self, inputs: list[dict]) -> list[dict]:
        """Convert enriched training inputs to HF-compatible format.

        Input format:  {prompt, completion, metadata}
        Output format: {text} (combined for causal LM training)
        """
        dataset = []
        for entry in inputs:
            combined_text = entry["prompt"]
            if not combined_text.endswith(entry.get("completion", "")):
                combined_text += "\n" + entry.get("completion", "")

            # Add EOS token if tokenizer is set
            if self.tokenizer and hasattr(self.tokenizer, "eos_token"):
                combined_text += self.tokenizer.eos_token

            dataset.append({"text": combined_text, "metadata": entry.get("metadata", {})})

        return dataset

    def from_jsonl(self, path: str | Path) -> list[dict]:
        """Load dataset from JSONL file."""
        path = Path(path)
        dataset = []
        with path.open("r") as f:
            for line in f:
                data = json.loads(line.strip())
                dataset.append(data)
        logger.info(f"Loaded {len(dataset)} samples from {path}")
        return dataset

    def to_jsonl(self, dataset: list[dict], path: str | Path) -> Path:
        """Save dataset to JSONL file."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w") as f:
            for entry in dataset:
                f.write(json.dumps(entry, default=str) + "\n")
        logger.info(f"Saved {len(dataset)} samples to {path}")
        return path

    def split(
        self,
        dataset: list[dict],
        train_ratio: float = 0.9,
        seed: int = 42,
    ) -> tuple[list[dict], list[dict]]:
        """Split dataset into train and eval sets."""
        import random

        rng = random.Random(seed)
        shuffled = dataset.copy()
        rng.shuffle(shuffled)
        split_idx = int(len(shuffled) * train_ratio)
        train = shuffled[:split_idx]
        eval_ = shuffled[split_idx:]
        logger.info(f"Split dataset: {len(train)} train, {len(eval_)} eval")
        return train, eval_

    def tokenize_dataset(self, dataset: list[dict]) -> Any:
        """Tokenize dataset for HF Trainer.

        Returns a HuggingFace Dataset object.
        """
        from datasets import Dataset

        texts = [entry["text"] for entry in dataset]
        hf_dataset = Dataset.from_dict({"text": texts})

        if self.tokenizer:
            def tokenize_fn(examples):
                return self.tokenizer(
                    examples["text"],
                    truncation=True,
                    max_length=self.max_length,
                    padding="max_length",
                )

            hf_dataset = hf_dataset.map(tokenize_fn, batched=True, remove_columns=["text"])

        return hf_dataset
