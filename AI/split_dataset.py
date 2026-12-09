
import json
import random
from pathlib import Path

dataset_dir = Path(__file__).resolve().parent / "dataset"

input_file = dataset_dir / "network_merged.jsonl"

train_file = dataset_dir / "train.jsonl"
val_file = dataset_dir / "validation.jsonl"
test_file = dataset_dir / "test.jsonl"

SEED = 42

print("=" * 60)
print("NETAI - SPLIT DATASET")
print("=" * 60)

if not input_file.exists():
    raise SystemExit("ERROR: network_merged.jsonl not found")

with input_file.open("r", encoding="utf-8-sig") as f:
    data = [
        json.loads(line)
        for line in f
        if line.strip()
    ]

total = len(data)

if total < 10:
    raise SystemExit("ERROR: Not enough samples")

random.Random(SEED).shuffle(data)

val_size = max(1, round(total * 0.1))
test_size = max(1, round(total * 0.1))
train_size = total - val_size - test_size

train_data = data[:train_size]

val_data = data[
    train_size:train_size + val_size
]

test_data = data[
    train_size + val_size:
]

def save_jsonl(file_path, rows):

    with file_path.open("w", encoding="utf-8") as f:

        for row in rows:

            f.write(
                json.dumps(
                    row,
                    ensure_ascii=False
                ) + "\n"
            )

def sample_keys(rows):

    return {
        json.dumps(
            row["messages"],
            ensure_ascii=False,
            sort_keys=True
        )
        for row in rows
    }

train_keys = sample_keys(train_data)
val_keys = sample_keys(val_data)
test_keys = sample_keys(test_data)

assert not train_keys.intersection(val_keys)
assert not train_keys.intersection(test_keys)
assert not val_keys.intersection(test_keys)

save_jsonl(train_file, train_data)
save_jsonl(val_file, val_data)
save_jsonl(test_file, test_data)

print("Total samples:", total)
print("Train samples:", len(train_data))
print("Validation samples:", len(val_data))
print("Test samples:", len(test_data))

print("-" * 60)

print("Train:", train_file)
print("Validation:", val_file)
print("Test:", test_file)

print("-" * 60)
print("Exact duplicate overlap: None")
print("Random seed:", SEED)
print("SPLIT COMPLETED")
print("=" * 60)
