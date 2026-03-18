"""
Centralized configuration loaded from environment variables / .env file.
Supports both local development and AWS deployment.
"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Environment ──────────────────────────────────────────
    environment: str = "development"  # development, staging, production

    # ── MongoDB ──────────────────────────────────────────────
    mongo_uri: str = "mongodb://localhost:27017"
    mongo_db_name: str = "llm_twin"

    # ── AWS / SQS ────────────────────────────────────────────
    aws_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_sqs_queue_url: str = ""

    # ── Qdrant ───────────────────────────────────────────────
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_api_key: str = ""
    qdrant_collection_name: str = "llm_twin_vectors"

    # ── Embeddings ───────────────────────────────────────────
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dim: int = 384

    # ── LLM ──────────────────────────────────────────────────
    base_model_id: str = "mistralai/Mistral-7B-Instruct-v0.2"
    huggingface_token: str = ""

    # ── Fine-tuning ──────────────────────────────────────────
    fine_tune_output_dir: str = "./output/fine_tuned"
    fine_tune_epochs: int = 3
    fine_tune_batch_size: int = 4
    fine_tune_learning_rate: float = 2e-4
    fine_tune_lora_r: int = 16
    fine_tune_lora_alpha: int = 32

    # ── Comet ML ─────────────────────────────────────────────
    comet_api_key: str = ""
    comet_project_name: str = "llm-twin"
    comet_workspace: str = ""

    # ── Inference ────────────────────────────────────────────
    inference_host: str = "0.0.0.0"
    inference_port: int = 8000
    inference_max_tokens: int = 2048

    # ── Monitoring ───────────────────────────────────────────
    prometheus_port: int = 9090

    # ── Bytewax Streaming (for distributed execution) ────────
    bytewax_worker_index: int = 0
    bytewax_worker_count: int = 1

    # ── Derived paths ────────────────────────────────────────
    @property
    def output_dir(self) -> Path:
        p = Path(self.fine_tune_output_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == "production"

    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.environment == "development"


settings = Settings()
