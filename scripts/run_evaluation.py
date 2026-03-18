"""Phase 7: Evaluate the fine-tuned model."""

import hashlib
from config.settings import settings
from evaluation.evaluator import ModelEvaluator
from evaluation.registry import ModelRegistry, ModelRecord
from utils.logger import get_logger

log = get_logger(__name__)

TEST_PROMPTS = [
    {"text": "Write a blog post about machine learning best practices.", "prompt": "Write about ML"},
    {"text": "Explain transformer architecture in simple terms.", "prompt": "Explain transformers"},
    {"text": "Create a LinkedIn post about career growth in tech.", "prompt": "Career growth post"},
]


def main():
    model_path = str(settings.output_dir / "final")
    log.info(f"Phase 7: Evaluating model at {model_path}")

    evaluator = ModelEvaluator(model_path)
    result = evaluator.evaluate(TEST_PROMPTS)

    if result.passed:
        log.info("Model PASSED evaluation — registering...")
        registry = ModelRegistry()
        record = ModelRecord(
            model_name="llm-twin",
            version="1.0.0",
            model_path=model_path,
            dataset_hash=hashlib.sha256(b"dataset-v1").hexdigest()[:12],
            metrics=result.metrics,
        )
        key = registry.register(record)
        registry.end()
        log.info(f"Model registered: {key}")
    else:
        log.warning("Model FAILED evaluation — not registering")
        log.warning(f"Metrics: {result.metrics}")


if __name__ == "__main__":
    main()
