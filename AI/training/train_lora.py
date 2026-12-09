
import json
import torch

from pathlib import Path
from datasets import load_dataset

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    TrainingArguments,
    Trainer,
    DataCollatorForSeq2Seq,
    set_seed
)

from peft import (
    LoraConfig,
    get_peft_model,
    TaskType
)

# ==========================================
# 1. CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = BASE_DIR / "model" / "Qwen2.5-0.5B-Instruct"

TRAIN_FILE = BASE_DIR / "dataset" / "train.jsonl"

VAL_FILE = BASE_DIR / "dataset" / "validation.jsonl"

OUTPUT_DIR = BASE_DIR / "model" / "NetAI-LoRA"

CHECKPOINT_DIR = BASE_DIR / "training" / "checkpoints"

MAX_LENGTH = 512

set_seed(42)

print("=" * 60)
print("NETAI - LORA TRAINING")
print("=" * 60)

if not torch.cuda.is_available():
    raise SystemExit("ERROR: CUDA is not available")

print("GPU:", torch.cuda.get_device_name(0))

print(
    "VRAM:",
    round(
        torch.cuda.get_device_properties(0).total_memory
        / 1024**3,
        2
    ),
    "GB"
)

# ==========================================
# 2. LOAD TOKENIZER
# ==========================================

print("\n[1/7] Loading tokenizer...")

tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL_PATH)
)

if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

tokenizer.padding_side = "right"

# ==========================================
# 3. LOAD BASE MODEL
# ==========================================

print("\n[2/7] Loading base model...")

model = AutoModelForCausalLM.from_pretrained(
    str(MODEL_PATH),
    torch_dtype=torch.float16
)

model.config.use_cache = False

# ==========================================
# 4. CONFIGURE LORA
# ==========================================

print("\n[3/7] Configuring LoRA...")

lora_config = LoraConfig(
    r=8,
    lora_alpha=16,
    lora_dropout=0.05,
    bias="none",
    task_type=TaskType.CAUSAL_LM,

    target_modules=[
        "q_proj",
        "k_proj",
        "v_proj",
        "o_proj"
    ]
)

model = get_peft_model(
    model,
    lora_config
)

# Keep trainable parameters in FP32
# for stable mixed-precision optimization.

for param in model.parameters():
    if param.requires_grad:
        param.data = param.data.float()

model.enable_input_require_grads()

model.print_trainable_parameters()

# ==========================================
# 5. LOAD DATASET
# ==========================================

print("\n[4/7] Loading dataset...")

dataset = load_dataset(
    "json",
    data_files={
        "train": str(TRAIN_FILE),
        "validation": str(VAL_FILE)
    }
)

print("Train samples:", len(dataset["train"]))
print("Validation samples:", len(dataset["validation"]))

# ==========================================
# 6. TOKENIZE CONVERSATIONS
# ==========================================

print("\n[5/7] Tokenizing dataset...")

def preprocess(example):

    input_ids = []
    labels = []

    messages = example["messages"]

    for message in messages:

        role = message["role"]
        content = message["content"]

        header = (
            "<|im_start|>"
            + role
            + "\n"
        )

        body = (
            content
            + "<|im_end|>\n"
        )

        header_ids = tokenizer.encode(
            header,
            add_special_tokens=False
        )

        body_ids = tokenizer.encode(
            body,
            add_special_tokens=False
        )

        input_ids.extend(header_ids)
        input_ids.extend(body_ids)

        labels.extend(
            [-100] * len(header_ids)
        )

        if role == "assistant":

            labels.extend(body_ids)

        else:

            labels.extend(
                [-100] * len(body_ids)
            )

    input_ids = input_ids[:MAX_LENGTH]
    labels = labels[:MAX_LENGTH]

    return {
        "input_ids": input_ids,
        "attention_mask": [1] * len(input_ids),
        "labels": labels
    }


tokenized_dataset = dataset.map(
    preprocess,
    remove_columns=dataset["train"].column_names
)

# Remove samples without assistant tokens

tokenized_dataset = tokenized_dataset.filter(
    lambda row: any(
        label != -100
        for label in row["labels"]
    )
)

print(
    "Usable train samples:",
    len(tokenized_dataset["train"])
)

print(
    "Usable validation samples:",
    len(tokenized_dataset["validation"])
)

if not len(tokenized_dataset["train"]):
    raise SystemExit("ERROR: Empty training dataset")

if not len(tokenized_dataset["validation"]):
    raise SystemExit("ERROR: Empty validation dataset")

data_collator = DataCollatorForSeq2Seq(
    tokenizer=tokenizer,
    padding=True,
    label_pad_token_id=-100,
    pad_to_multiple_of=8,
    return_tensors="pt"
)

# ==========================================
# 7. TRAINING CONFIGURATION
# ==========================================

training_args = TrainingArguments(

    output_dir=str(CHECKPOINT_DIR),

    num_train_epochs=3,

    per_device_train_batch_size=1,

    per_device_eval_batch_size=1,

    gradient_accumulation_steps=4,

    learning_rate=2e-4,

    warmup_ratio=0.05,

    weight_decay=0.01,

    fp16=True,

    gradient_checkpointing=True,

    gradient_checkpointing_kwargs={
        "use_reentrant": False
    },

    optim="adamw_torch",

    logging_steps=5,

    logging_first_step=True,

    eval_strategy="epoch",

    save_strategy="epoch",

    save_total_limit=2,

    load_best_model_at_end=True,

    metric_for_best_model="eval_loss",

    greater_is_better=False,

    prediction_loss_only=True,

    dataloader_num_workers=0,

    report_to="none",

    seed=42
)

trainer = Trainer(

    model=model,

    args=training_args,

    train_dataset=tokenized_dataset["train"],

    eval_dataset=tokenized_dataset["validation"],

    data_collator=data_collator
)

# ==========================================
# 8. START TRAINING
# ==========================================

print("\n[6/7] Starting LoRA training...")

print("=" * 60)

train_result = trainer.train()

eval_result = trainer.evaluate()

# ==========================================
# 9. SAVE TRAINED ADAPTER
# ==========================================

print("\n[7/7] Saving NetAI LoRA adapter...")

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

trainer.save_model(
    str(OUTPUT_DIR)
)

tokenizer.save_pretrained(
    str(OUTPUT_DIR)
)

trainer.save_state()

metrics = {
    "train": train_result.metrics,
    "validation": eval_result,
    "log_history": trainer.state.log_history
}

with open(
    OUTPUT_DIR / "training_metrics.json",
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        metrics,
        f,
        ensure_ascii=False,
        indent=4
    )

print("=" * 60)
print("NETAI TRAINING COMPLETED")
print("=" * 60)

print("Training loss:", train_result.training_loss)

print(
    "Validation loss:",
    eval_result.get("eval_loss")
)

print("Saved adapter:", OUTPUT_DIR)

print("=" * 60)
