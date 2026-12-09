
import json
import random

from pathlib import Path
from difflib import SequenceMatcher
from transformers import AutoTokenizer

BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "dataset"

MODEL_PATH = BASE_DIR / "model" / "Qwen2.5-0.5B-Instruct"

SEED = 42
rng = random.Random(SEED)

print("=" * 60)
print("NETAI - PREPARE DATASET V2")
print("=" * 60)


def load_jsonl(path):
    rows = []

    with path.open("r", encoding="utf-8-sig") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))

    return rows


def save_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(
                json.dumps(row, ensure_ascii=False) + "\n"
            )


def valid_sample(row):

    if not isinstance(row, dict):
        return False

    messages = row.get("messages")

    if not isinstance(messages, list) or not messages:
        return False

    for message in messages:

        if not isinstance(message, dict):
            return False

        if message.get("role") not in (
            "system", "user", "assistant"
        ):
            return False

        content = message.get("content")

        if not isinstance(content, str) or not content.strip():
            return False

    roles = [m["role"] for m in messages]

    if roles[0] == "system":
        roles = roles[1:]

    return (
        len(roles) >= 2
        and roles == ["user", "assistant"] * (len(roles) // 2)
    )


def sample_key(row):

    return json.dumps(
        row["messages"],
        ensure_ascii=False,
        sort_keys=True
    )


def user_text(row):

    return " ".join(
        m["content"].strip().lower()
        for m in row["messages"]
        if m["role"] == "user"
    )


# =====================================
# 1. LOAD ORIGINAL DATASET
# =====================================

train_data = load_jsonl(DATASET_DIR / "train.jsonl")
val_data = load_jsonl(DATASET_DIR / "validation.jsonl")
test_v1 = load_jsonl(DATASET_DIR / "test_v1.jsonl")

test_v2 = []

print("\nOriginal train:", len(train_data))
print("Original validation:", len(val_data))
print("Protected test V1:", len(test_v1))

original_data = train_data + val_data + test_v1

if not all(valid_sample(row) for row in original_data):
    raise SystemExit("ERROR: Invalid original dataset")

seen = {
    sample_key(row)
    for row in original_data
}

seen_questions = {
    user_text(row)
    for row in original_data
}

protected_questions = [
    user_text(row)
    for row in test_v1
]

duplicates = 0
invalid = 0
quarantined = []

# =====================================
# 2. LOAD NEW V2 FILES
# =====================================

files = sorted(
    DATASET_DIR.glob("network_train*_v2.jsonl")
)

print("\nNew V2 files:", len(files))

if len(files) != 8:
    raise SystemExit("ERROR: Expected 8 new V2 files")

for file in files:

    new_rows = []

    for row in load_jsonl(file):

        if not valid_sample(row):
            invalid += 1
            continue

        key = sample_key(row)
        question = user_text(row)

        if key in seen or question in seen_questions:
            duplicates += 1
            continue

        similarity = max(
            (
                SequenceMatcher(
                    None, question, old_question
                ).ratio()
                for old_question in protected_questions
            ),
            default=0
        )

        if similarity >= 0.85:

            quarantined.append(row)
            continue

        seen.add(key)
        seen_questions.add(question)

        new_rows.append(row)

    rng.shuffle(new_rows)

    # Keep separate test and validation samples
    # from each new topic.

    n = len(new_rows)

    if n < 3:
        raise SystemExit(
            f"ERROR: Too few valid samples in {file.name}"
        )

    test_size = max(1, round(n * 0.1))
    val_size = max(1, round(n * 0.1))

    test_v2.extend(new_rows[:test_size])

    val_data.extend(
        new_rows[test_size:test_size + val_size]
    )

    train_data.extend(
        new_rows[test_size + val_size:]
    )

    print(file.name, ":", n, "accepted samples")


# =====================================
# 3. CHECK DATASET OVERLAP
# =====================================

train_keys = {sample_key(r) for r in train_data}
val_keys = {sample_key(r) for r in val_data}
test1_keys = {sample_key(r) for r in test_v1}
test2_keys = {sample_key(r) for r in test_v2}

groups = [
    train_keys,
    val_keys,
    test1_keys,
    test2_keys
]

for i in range(len(groups)):
    for j in range(i + 1, len(groups)):

        if groups[i].intersection(groups[j]):
            raise SystemExit("ERROR: Dataset overlap")


# =====================================
# 4. SAVE V2 DATASET
# =====================================

rng.shuffle(train_data)
rng.shuffle(val_data)
rng.shuffle(test_v2)

save_jsonl(
    DATASET_DIR / "train_v2.jsonl",
    train_data
)

save_jsonl(
    DATASET_DIR / "validation_v2.jsonl",
    val_data
)

save_jsonl(
    DATASET_DIR / "test_v2.jsonl",
    test_v2
)

save_jsonl(
    DATASET_DIR / "quarantine_v2.jsonl",
    quarantined
)


# =====================================
# 5. CHECK TOKEN LENGTH
# =====================================

print("\nLoading tokenizer...")

tokenizer = AutoTokenizer.from_pretrained(
    str(MODEL_PATH)
)

all_rows = train_data + val_data + test_v1 + test_v2

lengths = []

for row in all_rows:

    tokens = tokenizer.apply_chat_template(
        row["messages"],
        tokenize=True,
        add_generation_prompt=False
    )

    lengths.append(len(tokens))

# =====================================
# 6. CHECK SIMILAR QUESTIONS
# =====================================

print("\nChecking similar questions...")

review = []

for group_name, rows in [
    ("validation_v2", val_data),
    ("test_v1", test_v1),
    ("test_v2", test_v2)
]:

    for index, row in enumerate(rows, 1):

        question = user_text(row)

        for train_row in train_data:

            train_question = user_text(train_row)

            ratio = SequenceMatcher(
                None,
                question,
                train_question
            ).ratio()

            if ratio >= 0.80:

                review.append({
                    "group": group_name,
                    "sample": index,
                    "similarity": round(ratio, 3),
                    "question": question,
                    "train_question": train_question
                })

with (
    DATASET_DIR / "similarity_review_v2.json"
).open("w", encoding="utf-8") as f:

    json.dump(
        review,
        f,
        ensure_ascii=False,
        indent=4
    )


# =====================================
# 7. SUMMARY
# =====================================

print("\n" + "=" * 60)
print("DATASET V2 PREPARATION COMPLETED")
print("=" * 60)

print("Train V2:", len(train_data))
print("Validation V2:", len(val_data))
print("Protected Test V1:", len(test_v1))
print("Test V2:", len(test_v2))

print("Total accepted samples:", len(all_rows))

print("Duplicate samples:", duplicates)
print("Invalid samples:", invalid)
print("Quarantined samples:", len(quarantined))

print("Exact overlap: None")
print("Similarity review pairs:", len(review))

print("-" * 60)

print("Minimum tokens:", min(lengths))
print("Maximum tokens:", max(lengths))

print(
    "Average tokens:",
    round(sum(lengths) / len(lengths), 2)
)

print(
    "Samples over 512 tokens:",
    sum(n > 512 for n in lengths)
)

print(
    "Samples over 768 tokens:",
    sum(n > 768 for n in lengths)
)

print(
    "Samples over 1024 tokens:",
    sum(n > 1024 for n in lengths)
)

print("=" * 60)
