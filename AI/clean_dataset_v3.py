import json
from pathlib import Path

root = Path("dataset/v3")
source = root / "processed/dataset_v3_normalized.jsonl"
output = root / "processed/dataset_v3_cleaned_preliminary.jsonl"
report = root / "review/cleaning_report_v3.json"

records = [
    json.loads(line)
    for line in source.read_text(
        encoding="utf-8-sig"
    ).splitlines()
    if line.strip()
]

assert len(records) == 2000

keep = records[1275 - 1]
remove = records[1343 - 1]

assert keep["messages"][1]["content"] == (
    "Có nên chạy ipconfig /release khi đang điều khiển máy từ xa?"
)

assert remove["messages"][1]["content"] == (
    "Có nên chạy ipconfig /release khi đang điều khiển máy từ xa không?"
)

assert len(keep["messages"]) == 3
assert len(remove["messages"]) == 3

cleaned = [
    obj for i, obj in enumerate(records, 1)
    if i != 1343
]

assert len(cleaned) == 1999

with output.open("w", encoding="utf-8") as f:
    for obj in cleaned:
        f.write(json.dumps(obj, ensure_ascii=False) + "\n")

details = {
    "input_samples": len(records),
    "output_samples": len(cleaned),
    "removed_samples": 1,
    "removed_original_sample_id": 1343,
    "kept_original_sample_id": 1275,
    "reason": "Duplicate intent and equivalent answer",
    "removed_record": remove,
    "kept_record": keep,
    "status": "preliminary_cleaning"
}

report.write_text(
    json.dumps(details, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 60)
print("NETAI - DATASET V3 PRELIMINARY CLEANING")
print("=" * 60)
print("Input samples:", len(records))
print("Removed samples: 1")
print("Removed sample ID: 1343")
print("Kept sample ID: 1275")
print("Output samples:", len(cleaned))
print("Output:", output.resolve())
print("Report:", report.resolve())
print("Original dataset was not modified.")
print("=" * 60)
