
import json
import time
import torch

from pathlib import Path
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel
from safetensors.torch import load_file

# =====================================
# 1. CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = BASE_DIR / "model" / "Qwen2.5-0.5B-Instruct"
ADAPTER_PATH = BASE_DIR / "model" / "NetAI-LoRA"
TEST_FILE = BASE_DIR / "dataset" / "test.jsonl"
OUTPUT_FILE = BASE_DIR / "training" / "evaluation_results.json"

print("=" * 60)
print("NETAI - MODEL EVALUATION")
print("=" * 60)

# =====================================
# 2. CHECK ADAPTER WEIGHTS
# =====================================

weights = load_file(
    str(ADAPTER_PATH / "adapter_model.safetensors")
)

invalid_weights = [
    name for name, tensor in weights.items()
    if not torch.isfinite(tensor).all().item()
]

if invalid_weights:
    print("ERROR: Invalid adapter weights")

    for name in invalid_weights:
        print(name)

    raise SystemExit(1)

print("Adapter weights: VALID")

del weights

# =====================================
# 3. LOAD MODEL
# =====================================

if not torch.cuda.is_available():
    raise SystemExit("ERROR: CUDA is not available")

print("Loading tokenizer...")

tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL_PATH)
)

if tokenizer.pad_token is None:
    tokenizer.pad_token = tokenizer.eos_token

print("Loading Qwen base model...")

base_model = AutoModelForCausalLM.from_pretrained(
    str(MODEL_PATH),
    torch_dtype=torch.float16
).to("cuda")

print("Loading NetAI LoRA adapter...")

model = PeftModel.from_pretrained(
    base_model,
    str(ADAPTER_PATH)
)

model.eval()
model.config.use_cache = True

print("Model loaded successfully")

# =====================================
# 4. LOAD TEST DATASET
# =====================================

with TEST_FILE.open("r", encoding="utf-8-sig") as f:
    test_data = [
        json.loads(line)
        for line in f
        if line.strip()
    ]

print("Test samples:", len(test_data))

# =====================================
# 5. GENERATE ANSWER
# =====================================

def generate_answer(messages):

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

    torch.cuda.synchronize()

    start_time = time.perf_counter()

    with torch.inference_mode():

        outputs = model.generate(
            **inputs,
            max_new_tokens=256,
            do_sample=False,
            temperature=None,
            top_p=None,
            top_k=None,
            pad_token_id=tokenizer.pad_token_id
        )

    torch.cuda.synchronize()

    elapsed = time.perf_counter() - start_time

    answer = tokenizer.decode(
        outputs[0][inputs["input_ids"].shape[1]:],
        skip_special_tokens=True
    )

    return answer.strip(), round(elapsed, 3)

# =====================================
# 6. SAVE RESULTS AFTER EACH TEST
# =====================================

def save_results(results):

    temp_file = OUTPUT_FILE.with_suffix(".tmp")

    with temp_file.open("w", encoding="utf-8") as f:

        json.dump(
            results,
            f,
            ensure_ascii=False,
            indent=4
        )

    temp_file.replace(OUTPUT_FILE)

# =====================================
# 7. COMPARE BASE MODEL AND LORA
# =====================================

results = []

try:

    for index, row in enumerate(test_data, 1):

        messages = row["messages"]

        reference = messages[-1]["content"]

        conversation = messages[:-1]

        question = conversation[-1]["content"]

        print("\n" + "=" * 60)
        print(f"TEST CASE {index}/{len(test_data)}")
        print("=" * 60)

        print("\nCAU HOI:")
        print(question)

        # Qwen before fine-tuning

        print("\nGenerating Qwen answer...", flush=True)

        with model.disable_adapter():

            base_answer, base_time = generate_answer(
                conversation
            )

        print("\nQWEN - BEFORE TRAINING:")
        print(base_answer)

        # NetAI after fine-tuning

        print("\nGenerating NetAI answer...", flush=True)

        lora_answer, lora_time = generate_answer(
            conversation
        )

        print("\nNETAI - AFTER TRAINING:")
        print(lora_answer)

        print("\nREFERENCE ANSWER:")
        print(reference)

        print("\nRESPONSE TIME:")
        print("Qwen:", base_time, "seconds")
        print("NetAI:", lora_time, "seconds")

        results.append({
            "test_id": index,
            "question": question,
            "conversation": conversation,
            "reference_answer": reference,
            "base_answer": base_answer,
            "lora_answer": lora_answer,
            "base_time_seconds": base_time,
            "lora_time_seconds": lora_time
        })

        save_results(results)

        print(
            f"\nSaved results: {len(results)}/{len(test_data)}",
            flush=True
        )

except KeyboardInterrupt:

    print("\nEvaluation stopped by user.")

    if results:
        save_results(results)
        print("Completed test results have been saved.")

except Exception as e:

    print("\nERROR:", str(e))

    if results:
        print("Previous completed results are preserved.")

    raise

# =====================================
# 8. SUMMARY
# =====================================

print("\n" + "=" * 60)

if len(results) == len(test_data):
    print("EVALUATION COMPLETED")
else:
    print("EVALUATION INCOMPLETE")

print("=" * 60)

print("Total test cases:", len(test_data))
print("Completed test cases:", len(results))

if results:

    avg_base = sum(
        r["base_time_seconds"] for r in results
    ) / len(results)

    avg_lora = sum(
        r["lora_time_seconds"] for r in results
    ) / len(results)

    print("Average Qwen time:", round(avg_base, 3), "seconds")

    print("Average NetAI time:", round(avg_lora, 3), "seconds")

    print("Saved results:", OUTPUT_FILE)

else:

    print("No completed test results.")

print("=" * 60)
