"""Phase 6: Build dataset and fine-tune the LLM."""

from fine_tuning.dataset_builder import DatasetBuilder
from fine_tuning.trainer import LLMTrainer
from utils.logger import get_logger

log = get_logger(__name__)


def main():
    log.info("Phase 6: Starting fine-tuning pipeline...")

    # Build dataset
    builder = DatasetBuilder()
    dataset = builder.build(limit=5000)
    log.info(f"Dataset ready: {len(dataset)} samples")

    # Train
    trainer = LLMTrainer()
    model_path = trainer.train(dataset)
    log.info(f"Fine-tuning complete. Model saved: {model_path}")


if __name__ == "__main__":
    main()
