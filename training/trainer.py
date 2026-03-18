"""LLM fine-tuning trainer with LoRA/QLoRA and Comet ML tracking."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

from config import get_logger, get_settings
from training.lora_config import (
    LoRAConfig,
    QLoRAConfig,
    TrainingConfig,
    get_default_qlora_config,
    get_default_training_config,
)
from training.dataset import DatasetBuilder

logger = get_logger(__name__)


class LLMTrainer:
    """Fine-tune an LLM using LoRA/QLoRA with experiment tracking via Comet."""

    def __init__(
        self,
        model_id: str | None = None,
        lora_config: LoRAConfig | QLoRAConfig | None = None,
        training_config: TrainingConfig | None = None,
    ):
        self.settings = get_settings()
        self.model_id = model_id or self.settings.hf_model_id
        self.lora_config = lora_config or get_default_qlora_config()
        self.training_config = training_config or get_default_training_config()
        self.model = None
        self.tokenizer = None
        self.trainer = None
        self._comet_experiment = None

    def _init_comet(self):
        """Initialize Comet ML experiment tracking."""
        try:
            import comet_ml

            self._comet_experiment = comet_ml.Experiment(
                api_key=self.settings.comet_api_key,
                project_name=self.settings.comet_project_name,
                workspace=self.settings.comet_workspace,
            )
            self._comet_experiment.log_parameters({
                "model_id": self.model_id,
                "lora_r": self.lora_config.r,
                "lora_alpha": self.lora_config.lora_alpha,
                "learning_rate": self.training_config.learning_rate,
                "epochs": self.training_config.num_train_epochs,
                "batch_size": self.training_config.per_device_train_batch_size,
                "max_seq_length": self.training_config.max_seq_length,
            })
            logger.info("Comet ML experiment initialized")
        except Exception as e:
            logger.warning(f"Comet ML init failed (continuing without): {e}")

    def load_model(self):
        """Load base model with quantization config."""
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig

        logger.info(f"Loading model: {self.model_id}")

        # Quantization config for QLoRA
        bnb_config = None
        if isinstance(self.lora_config, QLoRAConfig) and self.lora_config.load_in_4bit:
            bnb_config = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_compute_dtype=getattr(torch, self.lora_config.bnb_4bit_compute_dtype),
                bnb_4bit_quant_type=self.lora_config.bnb_4bit_quant_type,
                bnb_4bit_use_double_quant=self.lora_config.bnb_4bit_use_double_quant,
            )

        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_id,
            trust_remote_code=True,
            token=self.settings.hf_token,
        )
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token

        self.model = AutoModelForCausalLM.from_pretrained(
            self.model_id,
            quantization_config=bnb_config,
            device_map="auto",
            trust_remote_code=True,
            token=self.settings.hf_token,
        )
        self.model.config.use_cache = False

        logger.info(f"Model loaded: {self.model_id}")

    def _apply_lora(self):
        """Apply LoRA adapters to the model."""
        from peft import LoraConfig as PeftLoraConfig, get_peft_model, prepare_model_for_kbit_training

        if isinstance(self.lora_config, QLoRAConfig):
            self.model = prepare_model_for_kbit_training(self.model)

        peft_config = PeftLoraConfig(
            r=self.lora_config.r,
            lora_alpha=self.lora_config.lora_alpha,
            target_modules=self.lora_config.target_modules,
            lora_dropout=self.lora_config.lora_dropout,
            bias=self.lora_config.bias,
            task_type=self.lora_config.task_type,
        )

        self.model = get_peft_model(self.model, peft_config)
        trainable, total = self.model.get_nb_trainable_parameters()
        logger.info(
            f"LoRA applied: {trainable:,} trainable params / {total:,} total "
            f"({100 * trainable / total:.2f}%)"
        )

    def train(
        self,
        train_dataset: list[dict],
        eval_dataset: list[dict] | None = None,
    ) -> dict:
        """Run the fine-tuning loop.

        Args:
            train_dataset: List of {text} dicts for training
            eval_dataset: Optional list of {text} dicts for evaluation

        Returns:
            Training metrics dict
        """
        from transformers import TrainingArguments
        from trl import SFTTrainer

        self._init_comet()

        if self.model is None:
            self.load_model()

        self._apply_lora()

        # Prepare datasets
        builder = DatasetBuilder(tokenizer=self.tokenizer, max_length=self.training_config.max_seq_length)
        train_ds = builder.tokenize_dataset(train_dataset)
        eval_ds = builder.tokenize_dataset(eval_dataset) if eval_dataset else None

        # Training arguments
        training_args = TrainingArguments(
            output_dir=self.training_config.output_dir,
            num_train_epochs=self.training_config.num_train_epochs,
            per_device_train_batch_size=self.training_config.per_device_train_batch_size,
            per_device_eval_batch_size=self.training_config.per_device_eval_batch_size,
            gradient_accumulation_steps=self.training_config.gradient_accumulation_steps,
            learning_rate=self.training_config.learning_rate,
            weight_decay=self.training_config.weight_decay,
            warmup_ratio=self.training_config.warmup_ratio,
            lr_scheduler_type=self.training_config.lr_scheduler_type,
            fp16=self.training_config.fp16,
            bf16=self.training_config.bf16,
            logging_steps=self.training_config.logging_steps,
            save_steps=self.training_config.save_steps,
            eval_steps=self.training_config.eval_steps if eval_ds else None,
            eval_strategy="steps" if eval_ds else "no",
            save_total_limit=self.training_config.save_total_limit,
            seed=self.training_config.seed,
            gradient_checkpointing=self.training_config.gradient_checkpointing,
            optim=self.training_config.optim,
            report_to=self.training_config.report_to,
        )

        # SFT Trainer
        self.trainer = SFTTrainer(
            model=self.model,
            args=training_args,
            train_dataset=train_ds,
            eval_dataset=eval_ds,
            tokenizer=self.tokenizer,
            dataset_text_field="text",
            max_seq_length=self.training_config.max_seq_length,
        )

        logger.info("Starting fine-tuning...")
        train_result = self.trainer.train()

        # Save final model
        self.trainer.save_model(self.training_config.output_dir)
        self.tokenizer.save_pretrained(self.training_config.output_dir)

        metrics = train_result.metrics
        logger.info(f"Training complete. Metrics: {metrics}")

        # Log to Comet
        if self._comet_experiment:
            self._comet_experiment.log_metrics(metrics)
            self._comet_experiment.log_model(
                "llm-twin-candidate",
                self.training_config.output_dir,
            )
            self._comet_experiment.end()

        return metrics

    def save_candidate(self, path: str | None = None) -> str:
        """Save the fine-tuned model as an LLM Candidate."""
        path = path or self.training_config.output_dir
        if self.model:
            self.model.save_pretrained(path)
        if self.tokenizer:
            self.tokenizer.save_pretrained(path)
        logger.info(f"LLM Candidate saved to: {path}")
        return path
