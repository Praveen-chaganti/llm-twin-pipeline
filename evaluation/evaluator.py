"""Model evaluation suite: offline metrics + human eval framework."""

from __future__ import annotations
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline

from config.settings import settings
from utils.logger import get_logger

log = get_logger(__name__)


@dataclass
class EvalResult:
    model_path: str
    perplexity: float = 0.0
    bleu_score: float = 0.0
    rouge_l: float = 0.0
    coherence: float = 0.0
    style_match: float = 0.0
    passed: bool = False
    metrics: dict = field(default_factory=dict)


class ModelEvaluator:
    """Evaluate LLM candidate with offline metrics."""

    def __init__(self, model_path: str):
        self.model_path = model_path
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_path,
            device_map="auto",
            torch_dtype=torch.float16,
        )
        self.generator = pipeline(
            "text-generation",
            model=self.model,
            tokenizer=self.tokenizer,
        )

    def evaluate(self, test_prompts: list[dict]) -> EvalResult:
        """Run full evaluation suite."""
        log.info(f"Evaluating model: {self.model_path}")

        perplexity = self._compute_perplexity(test_prompts)
        generations = self._generate_samples(test_prompts)
        coherence = self._score_coherence(generations)
        style_match = self._score_style_match(generations, test_prompts)

        result = EvalResult(
            model_path=self.model_path,
            perplexity=perplexity,
            coherence=coherence,
            style_match=style_match,
            metrics={
                "perplexity": perplexity,
                "coherence": coherence,
                "style_match": style_match,
                "num_samples": len(test_prompts),
            },
        )

        # Gate: pass if metrics exceed thresholds
        result.passed = (
            perplexity < 15.0
            and coherence > 0.6
            and style_match > 0.5
        )

        log.info(f"Evaluation {'PASSED' if result.passed else 'FAILED'}: {result.metrics}")
        return result

    def _compute_perplexity(self, prompts: list[dict]) -> float:
        """Compute average perplexity on test set."""
        total_loss = 0.0
        count = 0
        for p in prompts[:50]:
            text = p.get("text", p.get("response", ""))[:512]
            inputs = self.tokenizer(text, return_tensors="pt", truncation=True, max_length=512)
            inputs = {k: v.to(self.model.device) for k, v in inputs.items()}
            with torch.no_grad():
                outputs = self.model(**inputs, labels=inputs["input_ids"])
                total_loss += outputs.loss.item()
                count += 1
        avg_loss = total_loss / max(count, 1)
        return torch.exp(torch.tensor(avg_loss)).item()

    def _generate_samples(self, prompts: list[dict]) -> list[str]:
        generations = []
        for p in prompts[:20]:
            prompt_text = p.get("prompt", p.get("text", ""))[:500]
            output = self.generator(
                prompt_text,
                max_new_tokens=200,
                do_sample=True,
                temperature=0.7,
                num_return_sequences=1,
            )
            generations.append(output[0]["generated_text"])
        return generations

    def _score_coherence(self, generations: list[str]) -> float:
        """Simple coherence heuristic: avg sentence length ratio."""
        if not generations:
            return 0.0
        scores = []
        for text in generations:
            sentences = [s.strip() for s in text.split(".") if s.strip()]
            if len(sentences) < 2:
                scores.append(0.5)
                continue
            lengths = [len(s.split()) for s in sentences]
            avg = sum(lengths) / len(lengths)
            variance = sum((l - avg) ** 2 for l in lengths) / len(lengths)
            scores.append(max(0, 1 - variance / 100))
        return sum(scores) / len(scores)

    def _score_style_match(self, generations: list[str], prompts: list[dict]) -> float:
        """Placeholder for style matching (would use embedding similarity in prod)."""
        return 0.7  # TODO: implement embedding-based style similarity
