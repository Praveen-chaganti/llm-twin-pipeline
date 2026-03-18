"""Phase 8: Quantize and validate the accepted model."""

from config.settings import settings
from optimization.quantizer import ModelQuantizer, ModelValidator
from utils.logger import get_logger

log = get_logger(__name__)

VALIDATION_PROMPTS = [
    "Write a technical blog post about vector databases.",
    "Create a LinkedIn post about AI trends in 2024.",
    "Explain how RAG works in a few paragraphs.",
]


def main():
    model_path = str(settings.output_dir / "final")
    log.info(f"Phase 8: Optimizing model at {model_path}")

    # Quantize
    quantizer = ModelQuantizer(model_path)
    optimized_path = quantizer.quantize_4bit()

    # Validate
    validator = ModelValidator(optimized_path)
    results = validator.validate(VALIDATION_PROMPTS)

    if results["passed"]:
        log.info(f"Twin LLM ready at: {optimized_path}")
    else:
        log.warning("Validation FAILED — review quantized model")
        for test in results["tests"]:
            if not test["passed"]:
                log.warning(f"  Failed: {test['prompt']}")


if __name__ == "__main__":
    main()
