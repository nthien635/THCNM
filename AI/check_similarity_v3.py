import json
import csv
import unicodedata
from pathlib import Path
from collections import Counter
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import numpy as np

ROOT = Path("dataset/v3")
INPUT = ROOT / "processed/dataset_v3_normalized.jsonl"
REVIEW = ROOT / "review"

REVIEW.mkdir(parents=True, exist_ok=True)

records = [
    json.loads(line)
    for line in INPUT.read_text(
        encoding="utf-8-sig"
    ).splitlines()
    if line.strip()
]

assert len(records) == 2000

def normalize(text):
    return " ".join(
        unicodedata.normalize(
            "NFC", text
        ).casefold().split()
    )

questions = []

for sample_id, obj in enumerate(records, 1):
    msgs = obj["messages"]
    turn = 0

    for i, msg in enumerate(msgs):
        if msg["role"] == "user":
            turn += 1

            questions.append({
                "sample_id": sample_id,
                "turn": turn,
                "question": msg["content"],
                "answer": msgs[i + 1]["content"]
            })

texts = [
    normalize(q["question"])
    for q in questions
]

print("Total samples:", len(records))
print("Total user questions:", len(texts))
print("Building TF-IDF matrices...")

word_vectorizer = TfidfVectorizer(
    analyzer="word",
    ngram_range=(1, 2),
    token_pattern=r"(?u)\b\w+\b",
    sublinear_tf=True,
    dtype=np.float32
)

char_vectorizer = TfidfVectorizer(
    analyzer="char",
    ngram_range=(2, 5),
    sublinear_tf=True,
    dtype=np.float32
)

word_matrix = word_vectorizer.fit_transform(texts)
char_matrix = char_vectorizer.fit_transform(texts)

print("Calculating similarity...")

pairs = []
groups = Counter()
affected = set()

for start in range(0, len(texts), 128):

    end = min(start + 128, len(texts))

    word_scores = cosine_similarity(
        word_matrix[start:end],
        word_matrix
    )

    char_scores = cosine_similarity(
        char_matrix[start:end],
        char_matrix
    )

    scores = (
        0.5 * word_scores +
        0.5 * char_scores
    )

    for local_i in range(end - start):

        i = start + local_i

        candidates = np.where(
            scores[local_i] >= 0.70
        )[0]

        for j in candidates:

            if j <= i:
                continue

            a = questions[i]
            b = questions[j]

            if a["sample_id"] == b["sample_id"]:
                continue

            score = float(scores[local_i, j])

            if score >= 0.90:
                level = "VERY_HIGH"
            elif score >= 0.80:
                level = "HIGH"
            else:
                level = "MODERATE"

            groups[level] += 1

            affected.add(a["sample_id"])
            affected.add(b["sample_id"])

            pairs.append({
                "similarity": round(score, 4),
                "level": level,
                "sample_a": a["sample_id"],
                "turn_a": a["turn"],
                "sample_b": b["sample_id"],
                "turn_b": b["turn"],
                "question_a": a["question"],
                "question_b": b["question"],
                "answer_a": a["answer"],
                "answer_b": b["answer"]
            })

pairs.sort(
    key=lambda x: x["similarity"],
    reverse=True
)

report = {
    "total_samples": len(records),
    "total_questions": len(questions),
    "threshold": 0.70,
    "total_candidate_pairs": len(pairs),
    "very_high_pairs": groups["VERY_HIGH"],
    "high_pairs": groups["HIGH"],
    "moderate_pairs": groups["MODERATE"],
    "affected_samples": len(affected),
    "pairs": pairs
}

json_path = REVIEW / "similarity_report_v3.json"

json_path.write_text(
    json.dumps(
        report,
        ensure_ascii=False,
        indent=2
    ),
    encoding="utf-8"
)

csv_path = REVIEW / "similarity_pairs_v3.csv"

fields = [
    "similarity",
    "level",
    "sample_a",
    "turn_a",
    "sample_b",
    "turn_b",
    "question_a",
    "question_b",
    "answer_a",
    "answer_b"
]

with csv_path.open(
    "w",
    encoding="utf-8-sig",
    newline=""
) as f:
    writer = csv.DictWriter(
        f,
        fieldnames=fields
    )
    writer.writeheader()
    writer.writerows(pairs)

print("=" * 60)
print("NETAI - DATASET V3 SIMILARITY AUDIT")
print("=" * 60)
print("Total samples:", len(records))
print("Total questions:", len(questions))
print("Similarity threshold: 0.70")
print("Candidate pairs:", len(pairs))
print("Very high (>=0.90):", groups["VERY_HIGH"])
print("High (0.80-0.90):", groups["HIGH"])
print("Moderate (0.70-0.80):", groups["MODERATE"])
print("Affected samples:", len(affected))
print("Automatically removed samples: 0")
print("=" * 60)

print("TOP 10 SIMILAR PAIRS")

for pair in pairs[:10]:
    print("-" * 60)
    print("Similarity:", pair["similarity"])
    print("Sample A:", pair["sample_a"])
    print("Question A:", pair["question_a"])
    print("Sample B:", pair["sample_b"])
    print("Question B:", pair["question_b"])

print("=" * 60)
print("JSON report:", json_path.resolve())
print("CSV report:", csv_path.resolve())
print("Dataset was not modified.")
print("=" * 60)
