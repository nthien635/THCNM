
import json
import time

from pathlib import Path
from statistics import mean

from rag_chat import NetAIRAGChat


# =====================================
# 1. CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent

TEST_PATH = BASE_DIR / "rag_test.jsonl"

RESULT_PATH = (
    BASE_DIR / "rag_evaluation_results.json"
)

SUMMARY_PATH = (
    BASE_DIR / "rag_evaluation_summary.json"
)

MODES = [
    {
        "name": "lora",
        "rag": False,
        "validation": False
    },
    {
        "name": "lora_rag",
        "rag": True,
        "validation": False
    },
    {
        "name": "lora_rag_validation",
        "rag": True,
        "validation": True
    }
]


# =====================================
# 2. LOAD TEST DATASET
# =====================================

def load_tests():

    with TEST_PATH.open(
        "r",
        encoding="utf-8-sig"
    ) as f:

        tests = [
            json.loads(line)
            for line in f
            if line.strip()
        ]

    if not tests:
        raise ValueError("Test dataset is empty")

    required_keys = {
        "id",
        "question",
        "expected_ids",
        "reference"
    }

    for item in tests:

        if not required_keys.issubset(item):
            raise ValueError(
                "Invalid test structure"
            )

    ids = [item["id"] for item in tests]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate test IDs")

    return tests


# =====================================
# 3. SAVE JSON
# =====================================

def save_json(path, data):

    temp_path = path.with_suffix(".tmp")

    with temp_path.open(
        "w",
        encoding="utf-8"
    ) as f:

        json.dump(
            data,
            f,
            ensure_ascii=False,
            indent=4
        )

    temp_path.replace(path)


# =====================================
# 4. RUN ONE EVALUATION
# =====================================

def run_test(chatbot, test, mode):

    chatbot.clear_history()

    chatbot.rag_enabled = mode["rag"]

    chatbot.validation_enabled = (
        mode["validation"]
    )

    result = chatbot.answer(
        test["question"]
    )

    retrieved_ids = [
        item["id"]
        for item in result["knowledge"]
    ]

    expected_ids = set(
        test["expected_ids"]
    )

    hit_at_1 = None
    hit_at_3 = None

    if mode["rag"]:

        hit_at_1 = bool(
            retrieved_ids
            and retrieved_ids[0] in expected_ids
        )

        hit_at_3 = any(
            item_id in expected_ids
            for item_id in retrieved_ids[:3]
        )

    return {
        "mode": mode["name"],

        "answer": result["answer"],

        "original_answer":
            result["original_answer"],

        "retrieved_ids": retrieved_ids,

        "retrieved_knowledge":
            result["knowledge"],

        "hit_at_1": hit_at_1,

        "hit_at_3": hit_at_3,

        "validation_passed":
            result["validation_passed"],

        "fallback_used":
            result["fallback_used"],

        "validation_issues":
            result["validation_issues"],

        "input_tokens":
            result["input_tokens"],

        "generated_tokens":
            result["generated_tokens"],

        "retrieval_time":
            result["retrieval_time"],

        "generation_time":
            result["generation_time"],

        "validation_time":
            result["validation_time"],

        "total_time":
            result["total_time"],

        "reached_token_limit":
            result["reached_token_limit"],

        "manual_score": None
    }


# =====================================
# 5. BUILD EVALUATION SUMMARY
# =====================================

def build_summary(results):

    summary = {}

    for mode in MODES:

        name = mode["name"]

        rows = [
            test["results"][name]
            for test in results
            if name in test["results"]
        ]

        if not rows:
            continue

        count = len(rows)

        data = {
            "total_questions": count,

            "average_total_time":
                round(
                    mean(
                        r["total_time"]
                        for r in rows
                    ),
                    4
                ),

            "average_retrieval_time":
                round(
                    mean(
                        r["retrieval_time"]
                        for r in rows
                    ),
                    4
                ),

            "average_generation_time":
                round(
                    mean(
                        r["generation_time"]
                        for r in rows
                    ),
                    4
                ),

            "average_validation_time":
                round(
                    mean(
                        r["validation_time"]
                        for r in rows
                    ),
                    6
                ),

            "average_input_tokens":
                round(
                    mean(
                        r["input_tokens"]
                        for r in rows
                    ),
                    2
                ),

            "average_generated_tokens":
                round(
                    mean(
                        r["generated_tokens"]
                        for r in rows
                    ),
                    2
                ),

            "fallback_count":
                sum(
                    r["fallback_used"]
                    for r in rows
                ),

            "empty_original_answers":
                sum(
                    not r["original_answer"].strip()
                    for r in rows
                ),

            "token_limit_count":
                sum(
                    r["reached_token_limit"]
                    for r in rows
                )
        }

        if mode["rag"]:

            data["hit_at_1"] = round(
                100 * sum(
                    r["hit_at_1"]
                    for r in rows
                ) / count,
                2
            )

            data["hit_at_3"] = round(
                100 * sum(
                    r["hit_at_3"]
                    for r in rows
                ) / count,
                2
            )

        else:

            data["hit_at_1"] = None
            data["hit_at_3"] = None

        if mode["validation"]:

            data["fallback_rate"] = round(
                100 * data["fallback_count"]
                / count,
                2
            )

            data["validator_pass_count"] = sum(
                r["validation_passed"] is True
                for r in rows
            )

        else:

            data["fallback_rate"] = None
            data["validator_pass_count"] = None

        summary[name] = data

    return summary


# =====================================
# 6. MAIN EVALUATION
# =====================================

def main():

    print("=" * 60)
    print("NETAI - RAG EVALUATION")
    print("=" * 60)

    tests = load_tests()

    print("Test questions:", len(tests))
    print("Evaluation modes:", len(MODES))

    total_runs = len(tests) * len(MODES)

    print("Total evaluation runs:", total_runs)

    # Load model only once

    chatbot = NetAIRAGChat()

    # Warm up the model

    print("\nWarming up model...")

    for mode in MODES:

        chatbot.clear_history()

        chatbot.rag_enabled = mode["rag"]

        chatbot.validation_enabled = (
            mode["validation"]
        )

        chatbot.answer(
            "DNS là gì?"
        )

    chatbot.clear_history()

    # Start evaluation

    results = []
    completed = 0

    start_time = time.perf_counter()

    for index, test in enumerate(tests):

        print("\n" + "=" * 60)

        print(
            f"QUESTION {index + 1}/{len(tests)}"
        )

        print("ID:", test["id"])

        print("Question:", test["question"])

        row = {
            "id": test["id"],

            "question": test["question"],

            "reference": test["reference"],

            "expected_ids":
                test["expected_ids"],

            "results": {}
        }

        # Rotate execution order

        offset = index % len(MODES)

        ordered_modes = (
            MODES[offset:]
            + MODES[:offset]
        )

        for mode in ordered_modes:

            name = mode["name"]

            result = run_test(
                chatbot,
                test,
                mode
            )

            row["results"][name] = result

            completed += 1

            print("\nMode:", name)

            print(
                "Progress:",
                f"{completed}/{total_runs}"
            )

            print(
                "Retrieved IDs:",
                result["retrieved_ids"]
            )

            print(
                "Fallback:",
                result["fallback_used"]
            )

            print(
                "Time:",
                result["total_time"],
                "seconds"
            )

            print(
                "Answer:",
                result["answer"]
            )

        results.append(row)

        # Save after each completed question

        save_json(
            RESULT_PATH,
            results
        )

    # Build final summary

    summary = build_summary(results)

    total_time = (
        time.perf_counter()
        - start_time
    )

    report = {
        "total_questions": len(tests),

        "completed_questions": len(results),

        "total_runs": completed,

        "evaluation_time_seconds":
            round(total_time, 4),

        "summary": summary
    }

    save_json(
        SUMMARY_PATH,
        report
    )

    print("\n" + "=" * 60)
    print("EVALUATION COMPLETED")
    print("=" * 60)

    print(
        "Completed questions:",
        len(results)
    )

    print(
        "Completed runs:",
        completed
    )

    print(
        "Evaluation time:",
        round(total_time, 2),
        "seconds"
    )

    for name, data in summary.items():

        print("\nMode:", name)

        print(
            json.dumps(
                data,
                ensure_ascii=False,
                indent=4
            )
        )

    print("\nResults saved to:")
    print(RESULT_PATH)

    print("\nSummary saved to:")
    print(SUMMARY_PATH)

    print("=" * 60)


if __name__ == "__main__":

    main()
