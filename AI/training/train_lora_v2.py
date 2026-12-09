
import os
import json
import torch
import numpy as np

from pathlib import Path
from datasets import Dataset
from peft import LoraConfig, get_peft_model

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    TrainingArguments,
    Trainer,
    set_seed
)

os.environ["TOKENIZERS_PARALLELISM"] = "false"

# =====================================
# 1. CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = (
    BASE_DIR / "model" / "Qwen2.5-0.5B-Instruct"
)

TRAIN_PATH = (
    BASE_DIR / "dataset" / "train_v2.jsonl"
)

VAL_PATH = (
    BASE_DIR / "dataset" / "validation_v2.jsonl"
)

OUTPUT_DIR = (
    BASE_DIR / "model" / "NetAI-LoRA-v2"
)

CHECKPOINT_DIR = (
    BASE_DIR / "training" / "checkpoints_v2"
)

MAX_LENGTH = 512
SEED = 42

set_seed(SEED)

print("=" * 60)
print("NETAI - LORA TRAINING VERSION 2")
print("=" * 60)

if not torch.cuda.is_available():
    raise SystemExit("ERROR: CUDA is not available")

print("PyTorch:", torch.__version__)
print("CUDA:", torch.version.cuda)
print("GPU:", torch.cuda.get_device_name(0))

print(
    "GPU VRAM:",
    round(
        torch.cuda.get_device_properties(0).total_memory
        / 1024**3,
        2
    ),
    "GB"
)

# =====================================
# 2. LOAD DATASET
# =====================================

def load_jsonl(path):

    with path.open("r", encoding="utf-8-sig") as f:

        return [
            json.loads(line)
            for line in f
            if line.strip()
        ]


train_rows = load_jsonl(TRAIN_PATH)
val_rows = load_jsonl(VAL_PATH)

print("\nTrain samples:", len(train_rows))
print("Validation samples:", len(val_rows))

if len(train_rows) != 184:
    raise SystemExit("ERROR: Expected 184 train samples")

if len(val_rows) != 24:
    raise SystemExit("ERROR: Expected 24 validation samples")

# =====================================
# 3. LOAD TOKENIZER
# =====================================

print("\nLoading tokenizer...")

tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL_PATH)
)

if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

tokenizer.padding_side = "right"

# =====================================
# 4. TOKENIZE AND MASK LABELS
# =====================================

def tokenize_sample(row):

    input_ids = []
    labels = []

    for message in row["messages"]:

        role = message["role"]
        content = message["content"]

        prefix = f"<|im_start|>{role}\n"
        body = content + "<|im_end|>\n"

        prefix_ids = tokenizer.encode(
            prefix,
            add_special_tokens=False
        )

        body_ids = tokenizer.encode(
            body,
            add_special_tokens=False
        )

        input_ids.extend(prefix_ids)
        input_ids.extend(body_ids)

        labels.extend(
            [-100] * len(prefix_ids)
        )

        if role == "assistant":

            labels.extend(body_ids)

        else:

            labels.extend(
                [-100] * len(body_ids)
            )

    if len(input_ids) > MAX_LENGTH:
        raise ValueError(
            f"Sample exceeds {MAX_LENGTH} tokens: "
            f"{len(input_ids)}"
        )

    if not any(label != -100 for label in labels):
        raise ValueError("Sample has no assistant tokens")

    return {
        "input_ids": input_ids,
        "attention_mask": [1] * len(input_ids),
        "labels": labels
    }


print("\nTokenizing dataset...")

train_dataset = Dataset.from_list(
    [
        tokenize_sample(row)
        for row in train_rows
    ]
)

val_dataset = Dataset.from_list(
    [
        tokenize_sample(row)
        for row in val_rows
    ]
)

print("Usable train samples:", len(train_dataset))
print("Usable validation samples:", len(val_dataset))

print(
    "Maximum train tokens:",
    max(len(row["input_ids"]) for row in train_dataset)
)

print(
    "Maximum validation tokens:",
    max(len(row["input_ids"]) for row in val_dataset)
)

# =====================================
# 5. DATA COLLATOR
# =====================================

def data_collator(features):

    max_len = max(
        len(f["input_ids"])
        for f in features
    )

    input_ids = []
    attention_masks = []
    labels = []

    for feature in features:

        pad_len = (
            max_len - len(feature["input_ids"])
        )

        input_ids.append(
            feature["input_ids"]
            + [tokenizer.pad_token_id] * pad_len
        )

        attention_masks.append(
            feature["attention_mask"]
            + [0] * pad_len
        )

        labels.append(
            feature["labels"]
            + [-100] * pad_len
        )

    return {
        "input_ids": torch.tensor(
            input_ids, dtype=torch.long
        ),
        "attention_mask": torch.tensor(
            attention_masks, dtype=torch.long
        ),
        "labels": torch.tensor(
            labels, dtype=torch.long
        )
    }

# =====================================
# 6. LOAD BASE MODEL
# =====================================

print("\nLoading base model...")

model = AutoModelForCausalLM.from_pretrained(
    str(MODEL_PATH),
    torch_dtype=torch.float16
)

model = model.to("cuda")

model.config.use_cache = False

model.gradient_checkpointing_enable()
model.enable_input_require_grads()

# =====================================
# 7. LORA CONFIGURATION
# =====================================

lora_config = LoraConfig(
    r=8,
    lora_alpha=16,
    lora_dropout=0.05,

    target_modules=[
        "q_proj",
        "k_proj",
        "v_proj",
        "o_proj"
    ],

    bias="none",
    task_type="CAUSAL_LM"
)

model = get_peft_model(
    model,
    lora_config
)

# Keep trainable parameters in FP32.

for name, parameter in model.named_parameters():

    if parameter.requires_grad:

        parameter.data = parameter.data.float()

print("\nTrainable parameters:")

model.print_trainable_parameters()

# =====================================
# 8. TRAINING ARGUMENTS
# =====================================

training_args = TrainingArguments(

    output_dir=str(CHECKPOINT_DIR),

    num_train_epochs=3,

    per_device_train_batch_size=1,
    per_device_eval_batch_size=1,

    gradient_accumulation_steps=4,

    learning_rate=2e-4,

    fp16=True,
    bf16=False,

    gradient_checkpointing=True,

    optim="adamw_torch",

    lr_scheduler_type="linear",
    warmup_ratio=0.03,

    weight_decay=0.01,
    max_grad_norm=1.0,

    logging_steps=5,

    eval_strategy="epoch",
    save_strategy="epoch",

    save_total_limit=2,

    load_best_model_at_end=True,
    metric_for_best_model="eval_loss",
    greater_is_better=False,

    prediction_loss_only=True,

    report_to="none",

    seed=SEED,
    data_seed=SEED,

    dataloader_num_workers=0,

    remove_unused_columns=False,

    label_names=["labels"]
)

# =====================================
# 9. INITIALIZE TRAINER
# =====================================

trainer = Trainer(
    model=model,

    args=training_args,

    train_dataset=train_dataset,
    eval_dataset=val_dataset,

    data_collator=data_collator
)

torch.cuda.reset_peak_memory_stats()

# =====================================
# 10. BASELINE VALIDATION
# =====================================

print("\nEvaluating model before training...")

baseline_metrics = trainer.evaluate()

print(
    "Initial validation loss:",
    baseline_metrics.get("eval_loss")
)

# =====================================
# 11. TRAIN MODEL
# =====================================

print("\nStarting NetAI V2 training...")

train_result = trainer.train()

print("\nTraining completed.")

# =====================================
# 12. FINAL VALIDATION
# =====================================

print("\nEvaluating best checkpoint...")

final_metrics = trainer.evaluate()

# =====================================
# 13. CHECK MODEL PARAMETERS
# =====================================

print("\nChecking adapter parameters...")

for name, parameter in model.named_parameters():

    if parameter.requires_grad:

        if not torch.isfinite(parameter).all().item():

            raise RuntimeError(
                f"Non-finite adapter parameter: {name}"
            )

print("Adapter parameters: All finite")

# =====================================
# 14. SAVE MODEL
# =====================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

model.config.use_cache = True

trainer.save_model(
    str(OUTPUT_DIR)
)

tokenizer.save_pretrained(
    str(OUTPUT_DIR)
)

# =====================================
# 15. SAVE TRAINING METRICS
# =====================================

def clean_json(value):

    if isinstance(value, dict):
        return {
            key: clean_json(item)
            for key, item in value.items()
        }

    if isinstance(value, (list, tuple)):
        return [
            clean_json(item)
            for item in value
        ]

    if isinstance(value, np.generic):
        value = value.item()

    if isinstance(value, float):
        if not np.isfinite(value):
            return None

    return value


metrics = {

    "model_version": "NetAI-LoRA-v2",

    "base_model": "Qwen2.5-0.5B-Instruct",

    "train_samples": len(train_dataset),

    "validation_samples": len(val_dataset),

    "epochs": 3,

    "max_length": MAX_LENGTH,

    "learning_rate": 2e-4,

    "lora_rank": 8,

    "lora_alpha": 16,

    "lora_dropout": 0.05,

    "baseline_metrics": baseline_metrics,

    "training_metrics": train_result.metrics,

    "final_metrics": final_metrics,

    "log_history": trainer.state.log_history,

    "best_checkpoint": (
        trainer.state.best_model_checkpoint
    ),

    "peak_gpu_memory_gb": round(
        torch.cuda.max_memory_allocated()
        / 1024**3,
        3
    )
}

with (
    OUTPUT_DIR / "training_metrics.json"
).open("w", encoding="utf-8") as f:

    json.dump(
        clean_json(metrics),
        f,
        ensure_ascii=False,
        indent=4,
        allow_nan=False
    )

# =====================================
# 16. SUMMARY
# =====================================

print("\n" + "=" * 60)
print("NETAI V2 TRAINING COMPLETED")
print("=" * 60)

print("Train samples:", len(train_dataset))
print("Validation samples:", len(val_dataset))

print(
    "Initial validation loss:",
    baseline_metrics.get("eval_loss")
)

print(
    "Training loss:",
    train_result.metrics.get("train_loss")
)

print(
    "Final validation loss:",
    final_metrics.get("eval_loss")
)

print(
    "Training runtime:",
    train_result.metrics.get("train_runtime"),
    "seconds"
)

print(
    "Peak GPU memory:",
    metrics["peak_gpu_memory_gb"],
    "GB"
)

print(
    "Best checkpoint:",
    trainer.state.best_model_checkpoint
)

print("Model saved to:", OUTPUT_DIR)

print("=" * 60)
