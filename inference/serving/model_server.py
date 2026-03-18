"""Model server: load and serve the Twin LLM."""

from __future__ import annotations
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline as hf_pipeline

from config.settings import settings
from utils.logger import get_logger

log = get_logger(__name__)


class ModelServer:
    """Load and serve the optimized Twin LLM for inference."""

    def __init__(self, model_path: str | None = None):
        self.model_path = model_path or str(settings.output_dir / "final")
        log.info(f"Loading model from: {self.model_path}")

        self.tokenizer = AutoTokenizer.from_pretrained(self.model_path)
        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_path,
            device_map="auto",
            torch_dtype=torch.float16,
        )
        self.pipe = hf_pipeline(
            "text-generation",
            model=self.model,
            tokenizer=self.tokenizer,
        )
        log.info("Model loaded and ready for inference")

    def generate(
        self,
        prompt: str,
        max_tokens: int = 1024,
        temperature: float = 0.7,
    ) -> str:
        """Generate text from a prompt."""
        output = self.pipe(
            prompt,
            max_new_tokens=max_tokens,
            do_sample=True,
            temperature=temperature,
            top_p=0.9,
            repetition_penalty=1.1,
            num_return_sequences=1,
        )
        generated = output[0]["generated_text"]
        # Strip the prompt from the output
        if generated.startswith(prompt):
            generated = generated[len(prompt):]
        return generated.strip()
