import json
from pathlib import Path
from collections import Counter

ROOT = Path("dataset/v3")
RAW = ROOT / "raw"
PROCESSED = ROOT / "processed"

PROCESSED.mkdir(parents=True, exist_ok=True)

files = sorted(RAW.glob("*.jsonl"))
records = []
systems_before = Counter()

for path in files:
    for line in path.read_text(
        encoding="utf-8-sig"
    ).splitlines():

        if not line.strip():
            continue

        obj = json.loads(line)
        records.append(obj)
        systems_before[obj["messages"][0]["content"]] += 1

assert len(files) == 39, "Unexpected file count"
assert len(records) == 2000, "Unexpected sample count"
assert len(systems_before) == 2, "Unexpected system prompts"

standard_prompt = systems_before.most_common(1)[0][0]

changed = 0

for obj in records:
    if obj["messages"][0]["content"] != standard_prompt:
        obj["messages"][0]["content"] = standard_prompt
        changed += 1

assert changed == 50, "Unexpected changed sample count"

output = PROCESSED / "dataset_v3_normalized.jsonl"

with output.open("w", encoding="utf-8") as f:
    for obj in records:
        f.write(
            json.dumps(obj, ensure_ascii=False) + "\n"
        )

verified = [
    json.loads(line)
    for line in output.read_text(
        encoding="utf-8"
    ).splitlines()
    if line.strip()
]

systems_after = Counter(
    obj["messages"][0]["content"]
    for obj in verified
)

assert len(verified) == 2000
assert len(systems_after) == 1

print("=" * 60)
print("NETAI - DATASET V3 NORMALIZATION")
print("=" * 60)
print("Input files:", len(files))
print("Input samples:", len(records))
print("System prompts before:", len(systems_before))
print("Normalized samples:", changed)
print("Unchanged samples:", len(records) - changed)
print("Output samples:", len(verified))
print("System prompts after:", len(systems_after))
print("=" * 60)
print("Output:", output.resolve())
print("Raw dataset was not modified.")
print("=" * 60)
