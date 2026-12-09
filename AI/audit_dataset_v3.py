import json
import pathlib
import unicodedata
from collections import Counter, defaultdict

ROOT = pathlib.Path("dataset/v3")
RAW = ROOT / "raw"
REVIEW = ROOT / "review"
REVIEW.mkdir(parents=True, exist_ok=True)

files = sorted(RAW.glob("*.jsonl"))

issues = []
records = []
file_counts = {}
systems = Counter()
questions = defaultdict(list)
answers = defaultdict(list)
conversations = defaultdict(list)
turn_counts = Counter()
test_overlap = []
test_status = {}

def normalize(text):
    return " ".join(
        unicodedata.normalize("NFC", text).casefold().split()
    )

for path in files:
    count = 0
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except Exception as e:
        issues.append({"file": path.name, "error": str(e)})
        continue

    for line_no, line in enumerate(lines, 1):
        if not line.strip():
            continue

        count += 1
        location = f"{path.name}:{line_no}"

        try:
            obj = json.loads(line)
            msgs = obj["messages"]

            if not isinstance(msgs, list) or len(msgs) < 3:
                raise ValueError("Invalid messages")

            for m in msgs:
                if not isinstance(m, dict):
                    raise ValueError("Invalid message object")
                if not isinstance(m.get("content"), str):
                    raise ValueError("Invalid content type")
                if not m["content"].strip():
                    raise ValueError("Empty content")

            roles = [m.get("role") for m in msgs]
            expected = ["system"] + ["user", "assistant"] * (
                (len(msgs) - 1) // 2
            )

            if roles != expected:
                raise ValueError("Invalid role order")

            systems[msgs[0]["content"]] += 1

            turns = (len(msgs) - 1) // 2
            turn_counts[turns] += 1

            signature = tuple(
                (m["role"], normalize(m["content"]))
                for m in msgs[1:]
            )
            conversations[signature].append(location)

            for i, m in enumerate(msgs[1:], 1):
                ref = f"{location}:message{i}"

                if m["role"] == "user":
                    questions[normalize(m["content"])].append(ref)
                elif m["role"] == "assistant":
                    answers[normalize(m["content"])].append(ref)

            records.append(obj)

        except Exception as e:
            issues.append({
                "location": location,
                "error": str(e)
            })

    file_counts[path.name] = count

duplicate_questions = {
    k: v for k, v in questions.items() if len(v) > 1
}

duplicate_answers = {
    k: v for k, v in answers.items() if len(v) > 1
}

duplicate_conversations = [
    v for v in conversations.values() if len(v) > 1
]

for filename in ["test_v1.jsonl", "test_v2.jsonl"]:
    path = pathlib.Path("dataset") / filename

    if not path.exists():
        test_status[filename] = "NOT FOUND"
        continue

    try:
        for i, line in enumerate(
            path.read_text(encoding="utf-8-sig").splitlines(), 1
        ):
            if not line.strip():
                continue

            obj = json.loads(line)

            for m in obj["messages"]:
                if m["role"] != "user":
                    continue

                key = normalize(m["content"])

                if key in questions:
                    test_overlap.append({
                        "test_file": filename,
                        "test_line": i,
                        "question": m["content"],
                        "v3_locations": questions[key]
                    })

        test_status[filename] = "CHECKED"

    except Exception as e:
        test_status[filename] = f"ERROR: {e}"

report = {
    "total_files": len(files),
    "total_raw_samples": sum(file_counts.values()),
    "valid_samples": len(records),
    "issues": issues,
    "single_turn_samples": turn_counts[1],
    "multi_turn_samples": sum(
        n for t, n in turn_counts.items() if t > 1
    ),
    "total_qa_turns": sum(
        t * n for t, n in turn_counts.items()
    ),
    "turn_distribution": dict(turn_counts),
    "unique_system_prompts": len(systems),
    "system_prompts": dict(systems),
    "duplicate_question_groups": len(duplicate_questions),
    "duplicate_answer_groups": len(duplicate_answers),
    "duplicate_conversation_groups": len(duplicate_conversations),
    "test_overlap_count": len(test_overlap),
    "test_status": test_status,
    "file_counts": file_counts,
    "duplicate_questions": duplicate_questions,
    "duplicate_answers": duplicate_answers,
    "duplicate_conversations": duplicate_conversations,
    "test_overlap": test_overlap
}

output = REVIEW / "audit_report_v3.json"

output.write_text(
    json.dumps(report, ensure_ascii=False, indent=2),
    encoding="utf-8"
)

print("=" * 60)
print("NETAI - DATASET V3 AUDIT")
print("=" * 60)
print("Total files:", len(files))
print("Total raw samples:", sum(file_counts.values()))
print("Valid samples:", len(records))
print("Structure / read issues:", len(issues))
print("Single-turn samples:", turn_counts[1])
print("Multi-turn samples:", report["multi_turn_samples"])
print("Total QA turns:", report["total_qa_turns"])
print("Unique system prompts:", len(systems))
print("Duplicate question groups:", len(duplicate_questions))
print("Duplicate answer groups:", len(duplicate_answers))
print("Duplicate conversation groups:", len(duplicate_conversations))
print("Exact test overlaps:", len(test_overlap))
print("Test V1:", test_status["test_v1.jsonl"])
print("Test V2:", test_status["test_v2.jsonl"])
print("=" * 60)
print("Report saved:", output.resolve())
print("Raw dataset was not modified.")
print("=" * 60)
