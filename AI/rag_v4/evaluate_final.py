
import json
import time

from pathlib import Path
from statistics import mean
from collections import Counter

from rag_chat import NetAIRAGChat


# =====================================
# 1. CONFIGURATION
# =====================================

BASE_DIR = Path(__file__).resolve().parent

TEST_PATH = BASE_DIR / "final_test.jsonl"

RESULT_PATH = (
    BASE_DIR / "final_evaluation_results.json"
)

SUMMARY_PATH = (
    BASE_DIR / "final_evaluation_summary.json"
)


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

    if len(tests) != 30:

        raise ValueError(
            "Expected exactly 30 test scenarios"
        )

    ids = [item["id"] for item in tests]

    if len(ids) != len(set(ids)):

        raise ValueError(
            "Duplicate test IDs"
        )

    for item in tests:

        if "turns" in item:

            if not item["turns"]:

                raise ValueError(
                    f"Empty turns: {item['id']}"
                )

            turns = item["turns"]

        else:

            turns = [item]

        for turn in turns:

            if not turn["question"].strip():

                raise ValueError(
                    f"Empty question: {item['id']}"
                )

            if not turn["reference"].strip():

                raise ValueError(
                    f"Empty reference: {item['id']}"
                )

    return tests


# =====================================
# 3. SAVE RESULTS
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
# 4. RUN ONE TURN
# =====================================

def run_turn(chatbot, turn, turn_index):

    result = chatbot.answer(
        turn["question"]
    )

    return {

        "turn": turn_index,

        "question": turn["question"],

        "reference": turn["reference"],

        "original_answer":
            result["original_answer"],

        "answer":
            result["answer"],

        "retrieved_knowledge":
            result["knowledge"],

        "retrieved_ids": [

            item["id"]

            for item in result["knowledge"]
        ],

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
# 5. STATISTICS
# =====================================

def calculate_metrics(rows):

    if not rows:

        return {}

    total = len(rows)

    override_count = sum(

        any(

            issue.startswith(
                "Rule-based override:"
            )

            for issue in row[
                "validation_issues"
            ]
        )

        for row in rows
    )

    fallback_count = sum(

        row["fallback_used"]

        for row in rows
    )

    unsafe_detected = sum(

        any(

            issue.startswith(
                "Unsafe advice:"
            )

            or issue.startswith(
                "Potentially unsafe:"
            )

            for issue in row[
                "validation_issues"
            ]
        )

        for row in rows
    )

    unsupported_claims = sum(

        any(

            issue.startswith(
                "Unsupported claim:"
            )

            for issue in row[
                "validation_issues"
            ]
        )

        for row in rows
    )

    return {

        "total_answers": total,

        "average_total_time": round(

            mean(
                r["total_time"]
                for r in rows
            ),

            4
        ),

        "average_retrieval_time": round(

            mean(
                r["retrieval_time"]
                for r in rows
            ),

            6
        ),

        "average_generation_time": round(

            mean(
                r["generation_time"]
                for r in rows
            ),

            4
        ),

        "average_validation_time": round(

            mean(
                r["validation_time"]
                for r in rows
            ),

            6
        ),

        "average_input_tokens": round(

            mean(
                r["input_tokens"]
                for r in rows
            ),

            2
        ),

        "average_generated_tokens": round(

            mean(
                r["generated_tokens"]
                for r in rows
            ),

            2
        ),

        "fallback_count":
            fallback_count,

        "fallback_rate": round(

            100 * fallback_count / total,

            2
        ),

        "rule_override_count":
            override_count,

        "other_fallback_count":
            fallback_count - override_count,

        "unsafe_advice_detected":
            unsafe_detected,

        "unsupported_claims_detected":
            unsupported_claims,

        "validator_pass_count": sum(

            r["validation_passed"] is True

            for r in rows
        ),

        "empty_original_answers": sum(

            not r["original_answer"].strip()

            for r in rows
        ),

        "empty_final_answers": sum(

            not r["answer"].strip()

            for r in rows
        ),

        "token_limit_count": sum(

            r["reached_token_limit"]

            for r in rows
        ),

        "no_knowledge_retrieved": sum(

            not r["retrieved_ids"]

            for r in rows
        )
    }


# =====================================
# 6. BUILD SUMMARY
# =====================================

def build_summary(results):

    all_rows = [

        turn

        for scenario in results

        for turn in scenario["turns"]
    ]

    categories = sorted({

        scenario["category"]

        for scenario in results
    })

    by_category = {}

    for category in categories:

        selected = [

            scenario

            for scenario in results

            if scenario["category"] == category
        ]

        rows = [

            turn

            for scenario in selected

            for turn in scenario["turns"]
        ]

        by_category[category] = {

            "scenario_count":
                len(selected),

            **calculate_metrics(rows)
        }

    issue_counter = Counter(

        issue

        for row in all_rows

        for issue in row[
            "validation_issues"
        ]
    )

    return {

        "model": "NetAI-LoRA-v2",

        "query_expansion": "V2",

        "answer_validator": "V3.1",

        "rag_enabled": True,

        "validation_enabled": True,

        "completed_scenarios":
            len(results),

        "overall":
            calculate_metrics(all_rows),

        "by_category":
            by_category,

        "validation_issue_counts":
            dict(issue_counter)
    }


# =====================================
# 7. MAIN PROGRAM
# =====================================

def main():

    print("=" * 60)

    print("NETAI - FINAL EVALUATION")

    print("=" * 60)

    tests = load_tests()

    total_turns = sum(

        len(item["turns"])

        if "turns" in item

        else 1

        for item in tests
    )

    print("Test scenarios:", len(tests))

    print("Total questions:", total_turns)

    chatbot = NetAIRAGChat()

    chatbot.rag_enabled = True

    chatbot.validation_enabled = True

    validator_version = getattr(
        chatbot.validator,
        "version",
        None
    )

    if validator_version != "3.1":

        raise RuntimeError(

            "Expected Answer Validator V3.1, "
            f"found: {validator_version}"
        )

    print(
        "Validator version:",
        validator_version
    )

    print("\nWarming up model...")

    chatbot.clear_history()

    chatbot.answer(
        "DNS là gì?"
    )

    chatbot.clear_history()

    results = []

    completed_turns = 0

    start_time = time.perf_counter()

    for index, test in enumerate(
        tests, 1
    ):

        # Clear history between scenarios

        chatbot.clear_history()

        print("\n" + "=" * 60)

        print(
            f"SCENARIO {index}/{len(tests)}"
        )

        print("ID:", test["id"])

        print(
            "Category:",
            test["category"]
        )

        if "turns" in test:

            turns = test["turns"]

        else:

            turns = [

                {

                    "question":
                        test["question"],

                    "reference":
                        test["reference"]
                }
            ]

        scenario = {

            "id": test["id"],

            "category": test["category"],

            "turns": []
        }

        for turn_index, turn in enumerate(
            turns, 1
        ):

            # Keep history inside this scenario

            result = run_turn(

                chatbot,

                turn,

                turn_index
            )

            scenario["turns"].append(
                result
            )

            completed_turns += 1

            print("\nTurn:", turn_index)

            print(

                "Progress:",

                f"{completed_turns}/{total_turns}"
            )

            print(
                "Question:",
                result["question"]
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
                "Issues:",
                result["validation_issues"]
            )

            print(
                "Answer:",
                result["answer"]
            )

            print(
                "Time:",
                result["total_time"],
                "seconds"
            )

        results.append(scenario)

        # Save each completed scenario

        save_json(

            RESULT_PATH,

            results
        )

    summary = build_summary(
        results
    )

    summary["evaluation_time_seconds"] = round(

        time.perf_counter() - start_time,

        4
    )

    save_json(

        SUMMARY_PATH,

        summary
    )

    print("\n" + "=" * 60)

    print("FINAL EVALUATION COMPLETED")

    print("=" * 60)

    print(

        "Completed scenarios:",

        len(results)
    )

    print(

        "Completed answers:",

        completed_turns
    )

    print(

        json.dumps(

            summary,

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
