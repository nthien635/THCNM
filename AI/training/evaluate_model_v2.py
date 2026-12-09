
import json
import time
import torch
import hashlib

from pathlib import Path
from peft import PeftModel
from safetensors.torch import load_file

from transformers import (
    AutoTokenizer,
    AutoModelForCausalLM,
    set_seed
)

# =====================================
# 1. CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = (
    BASE_DIR / "model" / "Qwen2.5-0.5B-Instruct"
)

LORA_V1_PATH = (
    BASE_DIR / "model" / "NetAI-LoRA-v1"
)

LORA_V2_PATH = (
    BASE_DIR / "model" / "NetAI-LoRA-v2"
)

TEST_V1_PATH = (
    BASE_DIR / "dataset" / "test_v1.jsonl"
)

TEST_V2_PATH = (
    BASE_DIR / "dataset" / "test_v2.jsonl"
)

OUTPUT_FILE = (
    BASE_DIR / "training" / "evaluation_results_v2.json"
)

SUMMARY_FILE = (
    BASE_DIR / "training" / "evaluation_summary_v2.json"
)

MAX_NEW_TOKENS = 256
SEED = 42

set_seed(SEED)

print("=" * 60)
print("NETAI - MODEL EVALUATION VERSION 2")
print("=" * 60)

if not torch.cuda.is_available():
    raise SystemExit("ERROR: CUDA is not available")

print("GPU:", torch.cuda.get_device_name(0))

# =====================================
# 2. CHECK ADAPTERS
# =====================================

def check_adapter(path):

    weight_path = path / "adapter_model.safetensors"

    weights = load_file(
        str(weight_path),
        device="cpu"
    )

    for name, tensor in weights.items():

        if not torch.isfinite(tensor).all().item():

            raise RuntimeError(
                f"Invalid parameter: {name}"
            )

    print(path.name, ": All parameters finite")


check_adapter(LORA_V1_PATH)
check_adapter(LORA_V2_PATH)

# =====================================
# 3. LOAD TEST DATA
# =====================================

def load_jsonl(path):

    with path.open(
        "r",
        encoding="utf-8-sig"
    ) as f:

        return [
            json.loads(line)
            for line in f
            if line.strip()
        ]


test_v1 = load_jsonl(TEST_V1_PATH)
test_v2 = load_jsonl(TEST_V2_PATH)

test_samples = []

for group, rows in [
    ("test_v1", test_v1),
    ("test_v2", test_v2)
]:

    for index, row in enumerate(rows, 1):

        messages = row["messages"]

        if messages[-1]["role"] != "assistant":

            raise ValueError(
                "Invalid reference answer"
            )

        test_samples.append({

            "test_id": f"{group}_{index:02d}",

            "group": group,

            "messages": messages[:-1],

            "reference_answer": (
                messages[-1]["content"]
            )
        })


print("\nTest V1:", len(test_v1))
print("Test V2:", len(test_v2))
print("Total test samples:", len(test_samples))

# =====================================
# 4. RESUME CONFIGURATION
# =====================================

fingerprint = hashlib.sha256(
    json.dumps(
        test_samples,
        ensure_ascii=False,
        sort_keys=True
    ).encode("utf-8")
).hexdigest()

run_config = {

    "dataset_hash": fingerprint,

    "max_new_tokens": MAX_NEW_TOKENS,

    "seed": SEED,

    "adapter_v1_hash": hashlib.sha256(
        (
            LORA_V1_PATH / "adapter_model.safetensors"
        ).read_bytes()
    ).hexdigest(),

    "adapter_v2_hash": hashlib.sha256(
        (
            LORA_V2_PATH / "adapter_model.safetensors"
        ).read_bytes()
    ).hexdigest()
}

results = []

if OUTPUT_FILE.exists():

    with OUTPUT_FILE.open(
        "r",
        encoding="utf-8"
    ) as f:

        previous = json.load(f)

    if previous.get("config") != run_config:

        raise SystemExit(
            "ERROR: Evaluation configuration changed. "
            "Rename the old results file before restarting."
        )

    results = previous.get("results", [])

completed_ids = {
    row["test_id"]
    for row in results
}

print("\nPreviously completed:", len(completed_ids))

# =====================================
# 5. SAVE RESULTS
# =====================================

def save_results():

    temp_file = OUTPUT_FILE.with_suffix(".tmp")

    payload = {

        "config": run_config,

        "completed_samples": len(results),

        "total_samples": len(test_samples),

        "results": results
    }

    with temp_file.open(
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            payload,
            f,
            ensure_ascii=False,
            indent=4
        )

    temp_file.replace(OUTPUT_FILE)

# =====================================
# 6. LOAD TOKENIZER AND MODEL
# =====================================

print("\nLoading tokenizer...")

tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL_PATH)
)

if tokenizer.pad_token is None:

    tokenizer.pad_token = tokenizer.eos_token


print("\nLoading base model...")

base_model = AutoModelForCausalLM.from_pretrained(
    str(MODEL_PATH),
    torch_dtype=torch.float16
)

base_model = base_model.to("cuda")

print("Loading NetAI LoRA V1...")

model = PeftModel.from_pretrained(
    base_model,
    str(LORA_V1_PATH),
    adapter_name="v1",
    is_trainable=False
)

print("Loading NetAI LoRA V2...")

model.load_adapter(
    str(LORA_V2_PATH),
    adapter_name="v2",
    is_trainable=False
)

model.eval()

model.config.use_cache = True

model.generation_config.do_sample = False
model.generation_config.temperature = None
model.generation_config.top_p = None
model.generation_config.top_k = None

# =====================================
# 7. GENERATE ANSWER
# =====================================

def generate_answer(
    messages,
    model_name,
    max_tokens=MAX_NEW_TOKENS
):

    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )

    inputs = tokenizer(
        prompt,
        return_tensors="pt",
        add_special_tokens=False
    ).to("cuda")

    input_length = inputs["input_ids"].shape[1]

    if model_name != "base":

        model.set_adapter(model_name)

    torch.cuda.synchronize()

    start_time = time.perf_counter()

    with torch.inference_mode():

        if model_name == "base":

            with model.disable_adapter():

                output = model.generate(

                    **inputs,

                    max_new_tokens=max_tokens,

                    do_sample=False,

                    pad_token_id=tokenizer.pad_token_id
                )

        else:

            output = model.generate(

                **inputs,

                max_new_tokens=max_tokens,

                do_sample=False,

                pad_token_id=tokenizer.pad_token_id
            )

    torch.cuda.synchronize()

    elapsed = time.perf_counter() - start_time

    generated_ids = output[0][input_length:]

    answer = tokenizer.decode(
        generated_ids,
        skip_special_tokens=True
    ).strip()

    token_count = generated_ids.numel()

    return {

        "answer": answer,

        "time_seconds": round(elapsed, 4),

        "generated_tokens": token_count,

        "tokens_per_second": round(
            token_count / elapsed,
            4
        ),

        "reached_token_limit": (
            token_count >= max_tokens
        )
    }

# =====================================
# 8. WARM UP GPU
# =====================================

print("\nWarming up GPU...")

warmup_messages = [

    {
        "role": "user",
        "content": "Xin chào."
    }
]

for name in ["base", "v1", "v2"]:

    generate_answer(
        warmup_messages,
        name,
        max_tokens=8
    )

print("GPU warm-up completed.")

# =====================================
# 9. EVALUATE THREE MODELS
# =====================================

model_names = ["base", "v1", "v2"]

try:

    for index, sample in enumerate(
        test_samples,
        1
    ):

        test_id = sample["test_id"]

        if test_id in completed_ids:

            print("Skipping completed:", test_id)

            continue

        messages = sample["messages"]

        question = messages[-1]["content"]

        print("\n" + "=" * 60)

        print(
            f"TEST {index}/{len(test_samples)}"
        )

        print("ID:", test_id)
        print("Question:", question)

        row = {

            "test_id": test_id,

            "group": sample["group"],

            "question": question,

            "conversation": messages,

            "reference_answer": (
                sample["reference_answer"]
            )
        }

        # Rotate model order to reduce
        # systematic timing bias.

        shift = (index - 1) % 3

        evaluation_order = (
            model_names[shift:]
            + model_names[:shift]
        )

        for name in evaluation_order:

            print("\nGenerating:", name)

            result = generate_answer(
                messages,
                name
            )

            row[name] = result

            print("Answer:", result["answer"])

            print(
                "Time:",
                result["time_seconds"],
                "seconds"
            )

            print(
                "Tokens:",
                result["generated_tokens"]
            )

        results.append(row)

        completed_ids.add(test_id)

        save_results()

        print("\nProgress saved.")

        print(
            "Completed:",
            len(results),
            "/",
            len(test_samples)
        )

except KeyboardInterrupt:

    save_results()

    print("\nEvaluation interrupted.")

    print("Completed samples saved.")

    print("Run the same script to resume.")

    raise SystemExit(0)

# =====================================
# 10. CALCULATE SUMMARY
# =====================================

def calculate_summary(rows):

    summary = {}

    for name in model_names:

        count = len(rows)

        if count == 0:
            continue

        total_time = sum(
            row[name]["time_seconds"]
            for row in rows
        )

        total_tokens = sum(
            row[name]["generated_tokens"]
            for row in rows
        )

        summary[name] = {

            "samples": count,

            "average_time_seconds": round(
                total_time / count,
                4
            ),

            "average_generated_tokens": round(
                total_tokens / count,
                2
            ),

            "overall_tokens_per_second": round(
                total_tokens / total_time,
                4
            ),

            "empty_answers": sum(
                not row[name]["answer"]
                for row in rows
            ),

            "token_limit_reached": sum(
                row[name]["reached_token_limit"]
                for row in rows
            )
        }

    return summary


summary = {

    "total_samples": len(results),

    "all_samples": calculate_summary(results),

    "test_v1": calculate_summary(
        [
            row for row in results
            if row["group"] == "test_v1"
        ]
    ),

    "test_v2": calculate_summary(
        [
            row for row in results
            if row["group"] == "test_v2"
        ]
    )
}

with SUMMARY_FILE.open(
    "w",
    encoding="utf-8"
) as f:

    json.dump(
        summary,
        f,
        ensure_ascii=False,
        indent=4
    )

# =====================================
# 11. PRINT FINAL RESULTS
# =====================================

print("\n" + "=" * 60)

print("NETAI V2 EVALUATION COMPLETED")

print("=" * 60)

print("Total samples:", len(results))

for name, data in summary["all_samples"].items():

    print("\nModel:", name)

    print(
        "Average response time:",
        data["average_time_seconds"],
        "seconds"
    )

    print(
        "Average generated tokens:",
        data["average_generated_tokens"]
    )

    print(
        "Tokens per second:",
        data["overall_tokens_per_second"]
    )

    print(
        "Empty answers:",
        data["empty_answers"]
    )

    print(
        "Token limit reached:",
        data["token_limit_reached"]
    )

print("\nResults saved to:", OUTPUT_FILE)

print("Summary saved to:", SUMMARY_FILE)

print("=" * 60)
