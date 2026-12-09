import torch
from pathlib import Path
from transformers import AutoModelForCausalLM, AutoTokenizer

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "model/Qwen2.5-1.5B-Instruct"

assert MODEL.exists(), "Model not found"
assert torch.cuda.is_available(), "CUDA not available"

dtype = (
    torch.bfloat16
    if torch.cuda.is_bf16_supported()
    else torch.float16
)

print("Loading Qwen2.5-1.5B-Instruct...")
print("GPU:", torch.cuda.get_device_name(0))
print("Precision:", dtype)

free, total = torch.cuda.mem_get_info()

print("Free VRAM:", round(free / 1024**3, 2), "GiB")

tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL),
    local_files_only=True
)

model = AutoModelForCausalLM.from_pretrained(
    str(MODEL),
    torch_dtype=dtype,
    low_cpu_mem_usage=True,
    local_files_only=True
)

model = model.to("cuda")
model.eval()

model.generation_config.do_sample = False
model.generation_config.temperature = 1.0
model.generation_config.top_p = 1.0
model.generation_config.top_k = 50

SYSTEM = (
    "Bạn là NetAI, trợ lý học tập và chẩn đoán "
    "mạng máy tính dành cho sinh viên. "
    "Trả lời bằng tiếng Việt, chính xác, rõ ràng "
    "và không suy đoán khi thiếu dữ liệu."
)

print("=" * 60)
print("NETAI - QWEN 1.5B BASE MODEL TEST")
print("Fine-tuning: OFF")
print("RAG: OFF")
print("Independent questions: ON")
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

    messages = [
        {"role": "system", "content": SYSTEM},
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
    ).to("cuda")

    if inputs["input_ids"].shape[1] > 512:
        print("Input too long.")
        continue

    torch.cuda.reset_peak_memory_stats()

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

    print("\nQwen 1.5B:", answer)
    print("Generated tokens:", len(generated))
    print("Reached token limit:", len(generated) >= 256)
    print(
        "Peak allocated VRAM:",
        round(torch.cuda.max_memory_allocated() / 1024**3, 3),
        "GiB"
    )

    del inputs, output, generated

print("Model test stopped.")
