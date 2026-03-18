"""QLoRA fine-tuning with PEFT + TRL, tracked by Comet."""

from __future__ import annotations
from pathlib import Path

import torch
from datasets import Dataset
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    TrainingArguments,
)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training
from trl import SFTTrainer

from config.settings import settings
from utils.logger import get_logger

log = get_logger(__name__)


class LLMTrainer:
    """Fine-tune a base LLM with QLoRA."""

    def __init__(self):
        self.model_id = settings.base_model_id
        self.output_dir = settings.output_dir
        self.tokenizer = None
        self.model = None

    def _load_model(self):
        """Load base model with 4-bit quantization."""
        log.info(f"Loading base model: {self.model_id}")

        bnb_config = BitsAndBytesConfig(
            load_in_4bit=True,
            bnb_4bit_quant_type="nf4",
            bnb_4bit_compute_dtype=torch.bfloat16,
            bnb_4bit_use_double_quant=True,
        )

        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_id,
            token=settings.huggingface_token,
            trust_remote_code=True,
        )
        self.tokenizer.pad_token = self.tokenizer.eos_token
        self.tokenizer.padding_side = "right"

        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_id,
            quantization_config=bnb_config,
            device_map="auto",
            token=settings.huggingface_token,
            trust_remote_code=True,
        )
        self.model = prepare_model_for_kbit_training(self.model)

        # Apply LoRA
        lora_config = LoraConfig(
            r=settings.fine_tune_lora_r,
            lora_alpha=settings.fine_tune_lora_alpha,
            target_modules=["q_proj", "k_proj", "v_proj", "o_proj"],
            lora_dropout=0.05,
            bias="none",
            task_type="CAUSAL_LM",
        )
        self.model = get_peft_model(self.model, lora_config)
        trainable, total = self.model.get_nb_trainable_parameters()
        log.info(f"Trainable params: {trainable:,} / {total:,} ({100*trainable/total:.2f}%)")

    def train(self, dataset: Dataset) -> Path:
        """Run fine-tuning and return the output directory."""
        self._load_model()

        # Initialize Comet experiment
        import comet_ml
        if settings.comet_api_key:
            comet_ml.init(
                api_key=settings.comet_api_key,
                project_name=settings.comet_project_name,
                workspace=settings.comet_workspace,
            )

        training_args = TrainingArguments(
            output_dir=str(self.output_dir),
            num_train_epochs=settings.fine_tune_epochs,
            per_device_train_batch_size=settings.fine_tune_batch_size,
            gradient_accumulation_steps=4,
            learning_rate=settings.fine_tune_learning_rate,
            weight_decay=0.01,
            warmup_ratio=0.03,
            logging_steps=10,
            save_strategy="epoch",
            fp16=True,
            report_to="comet_ml" if settings.comet_api_key else "none",
            optim="paged_adamw_8bit",
            lr_scheduler_type="cosine",
        )

        trainer = SFTTrainer(
            model=self.model,
            tokenizer=self.tokenizer,
            train_dataset=dataset,
            args=training_args,
            max_seq_length=2048,
            dataset_text_field="text",
            packing=True,
        )

        log.info("Starting fine-tuning...")
        trainer.train()

        save_path = self.output_dir / "final"
        trainer.save_model(str(save_path))
        self.tokenizer.save_pretrained(str(save_path))
        log.info(f"Model saved to {save_path}")

        return save_path
