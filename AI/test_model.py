import torch
from transformers import AutoTokenizer, AutoModelForCausalLM

MODEL_PATH = r"D:\NetAI_AI\model\Qwen2.5-0.5B-Instruct"

tokenizer = AutoTokenizer.from_pretrained(MODEL_PATH)

model = AutoModelForCausalLM.from_pretrained(
    MODEL_PATH,
    torch_dtype=torch.float16
).to("cuda")

messages = [
    {
        "role": "system",
        "content": "Bạn là NetAI, trợ lý hỗ trợ chẩn đoán sự cố mạng máy tính. Trả lời bằng tiếng Việt."
    },
    {
        "role": "user",
        "content": "Máy tính kết nối Wi-Fi nhưng không truy cập được Internet. Tôi nên kiểm tra gì?"
    }
]

prompt = tokenizer.apply_chat_template(
    messages,
    tokenize=False,
    add_generation_prompt=True
)

inputs = tokenizer(prompt, return_tensors="pt").to("cuda")

with torch.no_grad():
    outputs = model.generate(
        **inputs,
        max_new_tokens=200,
        temperature=0.7,
        do_sample=True
    )

answer = tokenizer.decode(
    outputs[0][inputs["input_ids"].shape[1]:],
    skip_special_tokens=True
)

print("\n===== PHẢN HỒI CỦA QWEN =====\n")
print(answer)
