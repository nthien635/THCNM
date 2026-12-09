
import json
import shutil
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATASET_DIR = BASE_DIR / "dataset"

TRAIN_FILE = DATASET_DIR / "train_v2.jsonl"
BACKUP_FILE = DATASET_DIR / "train_v2_before_clean.jsonl"
REMOVED_FILE = DATASET_DIR / "removed_overlap_v2.jsonl"

REMOVE_QUESTIONS = {
    "tôi ping gateway 192.168.1.1 nhưng nhận được request timed out.",
    "tôi chạy nslookup google.com và nhận được dns request timed out."
}


def user_text(row):
    return " ".join(
        m["content"].strip().lower()
        for m in row["messages"]
        if m["role"] == "user"
    )


def save_jsonl(path, rows):
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(
                json.dumps(row, ensure_ascii=False) + "\n"
            )


print("=" * 60)
print("NETAI - CLEAN DATASET V2")
print("=" * 60)

with TRAIN_FILE.open("r", encoding="utf-8-sig") as f:
    rows = [
        json.loads(line)
        for line in f
        if line.strip()
    ]

kept = []
removed = []

for row in rows:

    question = user_text(row)

    if question in REMOVE_QUESTIONS:
        removed.append(row)
        print("\nRemoved:", question)
    else:
        kept.append(row)

# Verify that exactly two expected samples were found.

matched = {
    user_text(row)
    for row in removed
}

if len(removed) != 2 or matched != REMOVE_QUESTIONS:
    raise SystemExit(
        "ERROR: Expected samples not found. No files changed."
    )

# Backup original training dataset.

if not BACKUP_FILE.exists():
    shutil.copy2(TRAIN_FILE, BACKUP_FILE)

# Save cleaned training dataset.

save_jsonl(TRAIN_FILE, kept)
save_jsonl(REMOVED_FILE, removed)

print("\n" + "=" * 60)
print("DATASET CLEANING COMPLETED")
print("=" * 60)

print("Train before cleaning:", len(rows))
print("Removed overlap samples:", len(removed))
print("Train after cleaning:", len(kept))

print("Backup saved:", BACKUP_FILE.name)
print("Removed samples saved:", REMOVED_FILE.name)

print("=" * 60)
