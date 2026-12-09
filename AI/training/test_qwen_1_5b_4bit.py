import torch
import time
import bitsandbytes as bnb
from pathlib import Path
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig
)

ROOT = Path(__file__).resolve().parent.parent
MODEL = ROOT / "model/Qwen2.5-1.5B-Instruct"

assert torch.cuda.is_available()
assert MODEL.exists()

torch.cuda.reset_peak_memory_stats()

dtype = (
    torch.bfloat16
    if torch.cuda.is_bf16_supported()
    else torch.float16
)

config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_use_double_quant=True,
    bnb_4bit_compute_dtype=dtype
)

print("=" * 60)
print("NETAI - QWEN 1.5B NF4 TEST")
print("=" * 60)

print("GPU:", torch.cuda.get_device_name(0))
print("Compute dtype:", dtype)
print("Loading model in 4-bit...")

tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL),
    local_files_only=True
)

model = AutoModelForCausalLM.from_pretrained(
    str(MODEL),
    quantization_config=config,
    device_map={"": 0},
    torch_dtype=dtype,
    local_files_only=True,
    low_cpu_mem_usage=True
)

model.eval()

layers_4bit = sum(
    isinstance(m, bnb.nn.Linear4bit)
    for m in model.modules()
)

assert layers_4bit > 0, "4-bit loading failed"

print("Loaded in 4-bit:", model.is_loaded_in_4bit)
print("4-bit linear layers:", layers_4bit)

print(
    "Model memory footprint:",
    round(model.get_memory_footprint() / 1024**3, 3),
    "GiB"
)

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

questions = [
    "ipconfig",
    "Máy tính nhận IP 169.254.10.20 thì bị lỗi gì?",
    "DNS timeout và NXDOMAIN khác nhau như thế nào?"
]

for i, question in enumerate(questions, 1):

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

    torch.cuda.synchronize()
    start = time.perf_counter()

    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=128,
            do_sample=False,
            eos_token_id=tokenizer.eos_token_id,
            pad_token_id=tokenizer.pad_token_id
        )

    torch.cuda.synchronize()
    elapsed = time.perf_counter() - start

    generated = output[
        0, inputs["input_ids"].shape[1]:
    ]

    answer = tokenizer.decode(
        generated,
        skip_special_tokens=True
    ).strip()

    print("-" * 60)
    print("Question", i, ":", question)
    print("Answer:", answer)
    print("Tokens:", len(generated))
    print("Seconds:", round(elapsed, 3))

    del inputs, output, generated

print("=" * 60)
print("QWEN 1.5B NF4 TEST COMPLETED")

print(
    "Peak allocated GiB:",
    round(torch.cuda.max_memory_allocated() / 1024**3, 3)
)

print(
    "Peak reserved GiB:",
    round(torch.cuda.max_memory_reserved() / 1024**3, 3)
)

free, total = torch.cuda.mem_get_info()

print(
    "Free GPU memory GiB:",
    round(free / 1024**3, 3)
)

print("=" * 60)
