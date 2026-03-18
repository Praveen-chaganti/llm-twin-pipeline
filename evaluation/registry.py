"""Model registry: log accepted models to Comet with metadata."""

from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from config.settings import settings
from utils.logger import get_logger

log = get_logger(__name__)


@dataclass
class ModelRecord:
    model_name: str
    version: str
    model_path: str
    dataset_hash: str
    metrics: dict
    owner: str = "llm-twin-pipeline"
    status: str = "accepted"
    registered_at: str = ""

    def __post_init__(self):
        if not self.registered_at:
            self.registered_at = datetime.now(timezone.utc).isoformat()


class ModelRegistry:
    """Register and manage model versions in Comet."""

    def __init__(self):
        self.experiment = None
        if settings.comet_api_key:
            import comet_ml
            self.experiment = comet_ml.Experiment(
                api_key=settings.comet_api_key,
                project_name=settings.comet_project_name,
                workspace=settings.comet_workspace,
            )

    def register(self, record: ModelRecord) -> str:
        """Log model to registry."""
        log.info(f"Registering model: {record.model_name} v{record.version}")

        if self.experiment:
            self.experiment.log_parameters({
                "model_name": record.model_name,
                "version": record.version,
                "status": record.status,
                "owner": record.owner,
            })
            self.experiment.log_metrics(record.metrics)
            self.experiment.log_model(
                record.model_name,
                record.model_path,
                metadata={
                    "version": record.version,
                    "dataset_hash": record.dataset_hash,
                    "registered_at": record.registered_at,
                },
            )
            self.experiment.add_tag("accepted")
            log.info(f"Model logged to Comet: {record.model_name}")
            return self.experiment.get_key()

        log.warning("Comet not configured — model registered locally only")
        return f"local:{record.model_name}:{record.version}"

    def end(self):
        if self.experiment:
            self.experiment.end()
