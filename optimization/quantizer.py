"""Model optimization: quantization (INT8, 4-bit) and validation."""

from __future__ import annotations
from pathlib import Path

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

from config.settings import settings
from utils.logger import get_logger

log = get_logger(__name__)


class ModelQuantizer:
    """Quantize an accepted LLM for efficient inference (Twin LLM)."""

    def __init__(self, model_path: str):
        self.model_path = model_path
        self.tokenizer = AutoTokenizer.from_pretrained(model_path)

    def quantize_int8(self, output_dir: str | None = None) -> str:
        """Load and quantize model to INT8."""
        output = output_dir or str(settings.output_dir / "twin_llm_int8")
        log.info(f"Quantizing to INT8: {self.model_path}")

        bnb_config = BitsAndBytesConfig(load_in_8bit=True)
        model = AutoModelForCausalLM.from_pretrained(
            self.model_path,
            quantization_config=bnb_config,
            device_map="auto",
        )
        model.save_pretrained(output)
        self.tokenizer.save_pretrained(output)
        log.info(f"INT8 model saved to: {output}")
        return output

    def quantize_4bit(self, output_dir: str | None = None) -> str:
        """Load and quantize model to 4-bit (NF4)."""
        output = output_dir or str(settings.output_dir / "twin_llm_4bit")
        log.info(f"Quantizing to 4-bit: {self.model_path}")

        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
        )
        model = AutoModelForCausalLM.from_pretrained(
            self.model_path,
            quantization_config=bnb_config,
            device_map="auto",
        )
        model.save_pretrained(output)
        self.tokenizer.save_pretrained(output)
        log.info(f"4-bit model saved to: {output}")
        return output


class ModelValidator:
    """Validate quantized model with regression tests."""

    def __init__(self, model_path: str):
        self.model_path = model_path

    def validate(self, test_prompts: list[str]) -> dict:
        """Run regression tests against the quantized model."""
        log.info(f"Validating quantized model: {self.model_path}")

        tokenizer = AutoTokenizer.from_pretrained(self.model_path)
        model = AutoModelForCausalLM.from_pretrained(
            self.model_path, device_map="auto", torch_dtype=torch.float16
        )

        results = {"passed": True, "tests": []}

        for prompt in test_prompts:
            inputs = tokenizer(prompt, return_tensors="pt", truncation=True, max_length=512)
            inputs = {k: v.to(model.device) for k, v in inputs.items()}

            with torch.no_grad():
                output = model.generate(
                    **inputs, max_new_tokens=100, do_sample=True, temperature=0.7
                )
            generated = tokenizer.decode(output[0], skip_special_tokens=True)

            test_passed = len(generated) > len(prompt)
            results["tests"].append({
                "prompt": prompt[:80],
                "output_length": len(generated),
                "passed": test_passed,
            })
            if not test_passed:
                results["passed"] = False

        passed = sum(1 for t in results["tests"] if t["passed"])
        log.info(f"Validation: {passed}/{len(results['tests'])} tests passed")
        return results
