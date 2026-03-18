"""LoRA / QLoRA fine-tuning configuration."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class LoRAConfig:
    """Configuration for LoRA fine-tuning."""
    r: int = 16                        # LoRA rank
    lora_alpha: int = 32               # LoRA alpha scaling
    target_modules: list[str] = field(
        default_factory=lambda: ["q_proj", "k_proj", "v_proj", "o_proj"]
    )
    lora_dropout: float = 0.05
    bias: str = "none"
    task_type: str = "CAUSAL_LM"


@dataclass
class QLoRAConfig(LoRAConfig):
    """Configuration for QLoRA (quantized LoRA) fine-tuning."""
    load_in_4bit: bool = True
    bnb_4bit_compute_dtype: str = "float16"
    bnb_4bit_quant_type: str = "nf4"
    bnb_4bit_use_double_quant: bool = True


@dataclass
class TrainingConfig:
    """Hyperparameters for the training loop."""
    output_dir: str = "./checkpoints"
    num_train_epochs: int = 3
    per_device_train_batch_size: int = 4
    per_device_eval_batch_size: int = 4
    gradient_accumulation_steps: int = 4
    learning_rate: float = 2e-4
    weight_decay: float = 0.01
    warmup_ratio: float = 0.03
    lr_scheduler_type: str = "cosine"
    max_seq_length: int = 2048
    fp16: bool = False
    bf16: bool = True
    logging_steps: int = 10
    save_steps: int = 100
    eval_steps: int = 100
    save_total_limit: int = 3
    seed: int = 42
    gradient_checkpointing: bool = True
    optim: str = "paged_adamw_8bit"
    report_to: str = "comet_ml"


def get_default_lora_config() -> LoRAConfig:
    return LoRAConfig()


def get_default_qlora_config() -> QLoRAConfig:
    return QLoRAConfig()


def get_default_training_config() -> TrainingConfig:
    return TrainingConfig()
