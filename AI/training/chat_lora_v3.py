import torch
from pathlib import Path
from transformers import AutoModelForCausalLM, AutoTokenizer
from peft import PeftModel

ROOT = Path(__file__).resolve().parent.parent

BASE = ROOT / "model/Qwen2.5-0.5B-Instruct"
ADAPTER = ROOT / "model/NetAI-LoRA-v3"

assert BASE.exists(), "Base model not found"
assert ADAPTER.exists(), "V3 adapter not found"

device = "cuda" if torch.cuda.is_available() else "cpu"

dtype = (
    torch.bfloat16
    if device == "cuda" and torch.cuda.is_bf16_supported()
    else torch.float16
    if device == "cuda"
    else torch.float32
)

print("Loading NetAI LoRA V3...")
print("Device:", device)
print("Precision:", dtype)

tokenizer = AutoTokenizer.from_pretrained(
    str(ADAPTER),
    local_files_only=True
)

base_model = AutoModelForCausalLM.from_pretrained(
    str(BASE),
    torch_dtype=dtype,
    local_files_only=True
)

model = PeftModel.from_pretrained(
    base_model,
    str(ADAPTER),
    is_trainable=False
)

model = model.to(device)
model.eval()

SYSTEM = (
    "Bạn là NetAI, trợ lý học tập và chẩn đoán "
    "mạng máy tính dành cho sinh viên. "
    "Trả lời bằng tiếng Việt, chính xác, rõ ràng "
    "và không suy đoán khi thiếu dữ liệu."
)

history = []

print("=" * 60)
print("NETAI V3 - DIRECT MODEL CHAT")
print("RAG: OFF")
print("Answer Validator: OFF")
print("Diagnosis Engine: OFF")
print("Type /reset to clear conversation")
print("Type /exit to quit")
print("=" * 60)

while True:

    try:
        question = input("\nBan: ").strip()
    except (KeyboardInterrupt, EOFError):
        break

    if not question:
        continue

    if question.lower() == "/exit":
        break

    if question.lower() == "/reset":
        history.clear()
        print("Conversation cleared.")
        continue

    messages = [
        {"role": "system", "content": SYSTEM}
    ] + history + [
        {"role": "user", "content": question}
    ]

    prompt = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )

    inputs = tokenizer(
        prompt,
        return_tensors="pt",
        add_special_tokens=False
    ).to(device)

    if inputs["input_ids"].shape[1] > 2048:
        print("Context too long. Use /reset.")
        continue

    with torch.inference_mode():

        output = model.generate(
            **inputs,
            max_new_tokens=256,
            do_sample=False,
            repetition_penalty=1.0,
            eos_token_id=tokenizer.eos_token_id,
            pad_token_id=tokenizer.pad_token_id
        )

    generated = output[
        0, inputs["input_ids"].shape[1]:
    ]

    answer = tokenizer.decode(
        generated,
        skip_special_tokens=True
    ).strip()

    print("\nNetAI V3:", answer)
    print("\nGenerated tokens:", len(generated))
    print("Reached token limit:", len(generated) >= 256)

    history.extend([
        {"role": "user", "content": question},
        {"role": "assistant", "content": answer}
    ])

print("NetAI V3 stopped.")
