import json
import csv
import numpy as np
from pathlib import Path
from transformers import AutoTokenizer

ROOT = Path("dataset/v3")
INPUT = ROOT / "processed/dataset_v3_cleaned_preliminary.jsonl"
REVIEW = ROOT / "review"
MODEL = Path("model/Qwen2.5-0.5B-Instruct")

REVIEW.mkdir(parents=True, exist_ok=True)

print("Loading tokenizer...")

tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL),
    local_files_only=True
)

assert tokenizer.chat_template, "Missing chat template"

records = [
    json.loads(line)
    for line in INPUT.read_text(
        encoding="utf-8-sig"
    ).splitlines()
    if line.strip()
]

assert len(records) == 1999

results = []

print("Analyzing token lengths...")

for sample_id, obj in enumerate(records, 1):

    messages = obj["messages"]

    token_ids = tokenizer.apply_chat_template(
        messages,
        tokenize=True,
        add_generation_prompt=False,
        truncation=False
    )

    total_tokens = len(token_ids)

    user_tokens = sum(
        len(tokenizer.encode(
            m["content"],
            add_special_tokens=False
        ))
        for m in messages
        if m["role"] == "user"
    )

    assistant_tokens = sum(
        len(tokenizer.encode(
            m["content"],
            add_special_tokens=False
        ))
        for m in messages
        if m["role"] == "assistant"
    )

    turns = sum(
        1 for m in messages
        if m["role"] == "user"
    )

    original_id = (
        sample_id
        if sample_id < 1343
        else sample_id + 1
    )

    results.append({
        "sample_id": sample_id,
        "original_sample_id": original_id,
        "turns": turns,
        "total_tokens": total_tokens,
        "user_content_tokens": user_tokens,
        "assistant_content_tokens": assistant_tokens,
        "first_question": messages[1]["content"]
    })

    if sample_id % 200 == 0:
        print(
            "Processed:",
            sample_id,
            "/",
            len(records)
        )

lengths = np.array([
    item["total_tokens"]
    for item in results
])

single_lengths = [
    item["total_tokens"]
    for item in results
    if item["turns"] == 1
]

multi_lengths = [
    item["total_tokens"]
    for item in results
    if item["turns"] > 1
]

limits = [256, 512, 768, 1024, 1536, 2048]

limit_stats = {}

for limit in limits:

    fitting = int(np.sum(lengths <= limit))
    exceeding = int(np.sum(lengths > limit))

    limit_stats[str(limit)] = {
        "fitting_samples": fitting,
        "exceeding_samples": exceeding,
        "coverage_percent": round(
            fitting / len(records) * 100,
            2
        )
    }

longest = sorted(
    results,
    key=lambda x: x["total_tokens"],
    reverse=True
)

report = {
    "model": str(MODEL),
    "total_samples": len(records),
    "total_tokens": int(lengths.sum()),
    "min_tokens": int(lengths.min()),
    "max_tokens": int(lengths.max()),
    "mean_tokens": round(
        float(lengths.mean()), 2
    ),
    "median_tokens": float(
        np.median(lengths)
    ),
    "p90_tokens": float(
        np.percentile(lengths, 90)
    ),
    "p95_tokens": float(
        np.percentile(lengths, 95)
    ),
    "p99_tokens": float(
        np.percentile(lengths, 99)
    ),
    "single_turn_samples": len(single_lengths),
    "single_turn_mean_tokens": round(
        float(np.mean(single_lengths)), 2
    ),
    "multi_turn_samples": len(multi_lengths),
    "multi_turn_mean_tokens": round(
        float(np.mean(multi_lengths)), 2
    ),
    "limit_statistics": limit_stats,
    "top_20_longest_samples": longest[:20]
}

json_path = REVIEW / "token_report_v3.json"

json_path.write_text(
    json.dumps(
        report,
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)

csv_path = REVIEW / "token_lengths_v3.csv"

with csv_path.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:

    writer = csv.DictWriter(
        f,
        fieldnames=list(results[0].keys())
    )

    writer.writeheader()
    writer.writerows(longest)

print("=" * 65)
print("NETAI - DATASET V3 TOKEN AUDIT")
print("=" * 65)

print("Total samples:", len(records))
print("Total tokens:", report["total_tokens"])
print("Minimum tokens:", report["min_tokens"])
print("Maximum tokens:", report["max_tokens"])
print("Average tokens:", report["mean_tokens"])
print("Median tokens:", report["median_tokens"])
print("P90 tokens:", report["p90_tokens"])
print("P95 tokens:", report["p95_tokens"])
print("P99 tokens:", report["p99_tokens"])

print("-" * 65)

print(
    "Single-turn samples:",
    report["single_turn_samples"]
)

print(
    "Single-turn average tokens:",
    report["single_turn_mean_tokens"]
)

print(
    "Multi-turn samples:",
    report["multi_turn_samples"]
)

print(
    "Multi-turn average tokens:",
    report["multi_turn_mean_tokens"]
)

print("=" * 65)
print("MAX LENGTH COVERAGE")
print("=" * 65)

for limit, stat in limit_stats.items():

    print(
        "Max length:", limit,
        "| Fit:", stat["fitting_samples"],
        "| Exceed:", stat["exceeding_samples"],
        "| Coverage:", stat["coverage_percent"], "%"
    )

print("=" * 65)
print("TOP 10 LONGEST SAMPLES")
print("=" * 65)

for item in longest[:10]:

    print("-" * 65)
    print("Sample ID:", item["sample_id"])
    print(
        "Original sample ID:",
        item["original_sample_id"]
    )
    print("Turns:", item["turns"])
    print("Tokens:", item["total_tokens"])
    print("Question:", item["first_question"])

print("=" * 65)
print("JSON report:", json_path.resolve())
print("CSV report:", csv_path.resolve())
print("No samples were truncated or removed.")
print("Dataset was not modified.")
print("=" * 65)
