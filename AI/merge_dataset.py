
import json
from pathlib import Path

dataset_dir = Path(__file__).resolve().parent / "dataset"
output_file = dataset_dir / "network_merged.jsonl"

files = sorted(dataset_dir.glob("network_train*.jsonl"))

all_data = []
seen = set()

total = 0
duplicates = 0
errors = 0

print("=" * 60)
print("NETAI - MERGE DATASET")
print("=" * 60)

for file in files:

    count = 0

    with file.open("r", encoding="utf-8-sig") as f:

        for line_number, line in enumerate(f, 1):

            if not line.strip():
                continue

            total += 1

            try:
                data = json.loads(line)
                messages = data["messages"]

                if not isinstance(messages, list) or not messages:
                    raise ValueError("Invalid messages")

                for message in messages:

                    if message.get("role") not in (
                        "system", "user", "assistant"
                    ):
                        raise ValueError("Invalid role")

                    content = message.get("content")

                    if not isinstance(content, str) or not content.strip():
                        raise ValueError("Invalid content")

                roles = [m["role"] for m in messages]

                if roles[0] == "system":
                    roles = roles[1:]

                if (
                    not roles
                    or len(roles) % 2 != 0
                    or roles != ["user", "assistant"] * (len(roles) // 2)
                ):
                    raise ValueError("Invalid conversation order")

                key = json.dumps(
                    messages,
                    ensure_ascii=False,
                    sort_keys=True
                )

                if key in seen:
                    duplicates += 1
                    continue

                seen.add(key)
                all_data.append({"messages": messages})
                count += 1

            except (ValueError, KeyError, TypeError, AttributeError) as e:
                errors += 1
                print(f"ERROR: {file.name}, line {line_number}: {e}")

    print(f"{file.name}: {count} unique samples")

if not all_data:
    raise SystemExit("ERROR: No valid samples found.")

with output_file.open("w", encoding="utf-8") as f:

    for data in all_data:
        f.write(json.dumps(data, ensure_ascii=False) + "\n")

print("=" * 60)
print("MERGE COMPLETED")
print("=" * 60)

print("Total files:", len(files))
print("Total samples:", total)
print("Duplicate samples:", duplicates)
print("Invalid samples:", errors)
print("Final dataset:", len(all_data))
print("Output:", output_file)
print("=" * 60)
