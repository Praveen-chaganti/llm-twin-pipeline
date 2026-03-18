"""Prompt and response monitoring via Comet."""

from __future__ import annotations
from datetime import datetime, timezone
from typing import Optional

from config.settings import settings
from utils.logger import get_logger

log = get_logger(__name__)


class PromptMonitor:
    """Track prompts, responses, and quality metrics in Comet."""

    def __init__(self):
        self.experiment = None
        if settings.comet_api_key:
            import comet_ml
            self.experiment = comet_ml.Experiment(
                api_key=settings.comet_api_key,
                project_name=f"{settings.comet_project_name}-monitoring",
                workspace=settings.comet_workspace,
            )

    def log_interaction(
        self,
        prompt: str,
        response: str,
        latency_ms: float,
        content_type: str,
        rag_sources: int = 0,
        metadata: dict | None = None,
    ):
        """Log a single prompt-response interaction."""
        if not self.experiment:
            return

        self.experiment.log_text(prompt, metadata={"type": "prompt"})
        self.experiment.log_text(response, metadata={"type": "response"})
        self.experiment.log_metrics({
            "latency_ms": latency_ms,
            "prompt_length": len(prompt),
            "response_length": len(response),
            "rag_sources_used": rag_sources,
        })
        self.experiment.log_parameters({
            "content_type": content_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

    def log_safety_violation(self, prompt: str, violation_type: str, details: str = ""):
        if self.experiment:
            self.experiment.log_text(
                f"SAFETY VIOLATION [{violation_type}]: {details}\nPrompt: {prompt[:500]}",
                metadata={"type": "safety_violation"},
            )

    def log_hallucination(self, prompt: str, response: str, confidence: float):
        if self.experiment:
            self.experiment.log_text(
                f"HALLUCINATION (conf={confidence:.2f})\nPrompt: {prompt[:300]}\nResponse: {response[:500]}",
                metadata={"type": "hallucination_flag"},
            )

    def end(self):
        if self.experiment:
            self.experiment.end()
