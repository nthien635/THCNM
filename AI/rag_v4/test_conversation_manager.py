
from conversation_manager import ConversationManager


manager = ConversationManager()

history = []

questions = [

    "Máy tính của tôi kết nối Wi-Fi "
    "nhưng không truy cập được Internet.",

    "Tôi đã chạy ipconfig /all và thấy "
    "địa chỉ IP là 192.168.1.105, "
    "Gateway là 192.168.1.1.",

    "Tôi ping Gateway và 8.8.8.8 "
    "đều thành công nhưng không mở được google.com.",

    "Tôi chạy nslookup google.com "
    "thì báo DNS request timed out.",

    "Tôi đã khắc phục được lỗi, "
    "hiện tại website truy cập bình thường."
]

expected_rules = [

    None,

    "check_connectivity",

    "check_dns",

    "dns_timeout",

    "resolved"
]

passed = 0

total = 0

print("=" * 60)

print("NETAI CONVERSATION MANAGER TEST")

print("=" * 60)

for index, question in enumerate(questions):

    state = manager.build_state(
        history,
        question
    )

    result = manager.guided_answer(
        question,
        state
    )

    actual_rule = (
        result[0] if result else None
    )

    ok = (
        actual_rule == expected_rules[index]
    )

    passed += int(ok)

    total += 1

    print("\nTest:", index + 1)

    print("Question:", question)

    print("State:", state)

    print("Rule:", actual_rule)

    print("Result:", "PASS" if ok else "FAIL")

    history.append({
        "role": "user",
        "content": question
    })

    history.append({
        "role": "assistant",
        "content": result[1] if result else
        "Bạn hãy cung cấp thêm thông tin."
    })

    # Match the current website history limit.

    history = history[-6:]


# Test 6: Do not use AI-generated facts.

state = manager.build_state(
    [
        {
            "role": "assistant",
            "content": "IP là 192.168.1.20."
        }
    ],
    "Máy tính của tôi bị lỗi mạng."
)

ok = state["ipv4"] is None

passed += int(ok)

total += 1

print("\nTest 6:", "PASS" if ok else "FAIL")


# Test 7: Do not assume unresolved problem is fixed.

ok = not manager.is_resolved(
    "Tôi chưa khắc phục được lỗi."
)

passed += int(ok)

total += 1

print("Test 7:", "PASS" if ok else "FAIL")


# Test 8: Detect irrelevant printer advice.

state = manager.build_state(
    [],
    "Máy tính không truy cập được Internet."
)

ok = manager.check_relevance(
    "Hãy kiểm tra địa chỉ IP của máy in.",
    state
) is not None

passed += int(ok)

total += 1

print("Test 8:", "PASS" if ok else "FAIL")


# Test 9: Allow legitimate printer questions.

state = manager.build_state(
    [],
    "Tôi không kết nối được máy in mạng."
)

ok = manager.check_relevance(
    "Hãy kiểm tra địa chỉ IP của máy in.",
    state
) is None

passed += int(ok)

total += 1

print("Test 9:", "PASS" if ok else "FAIL")


# Test 10: Do not treat conditional text
# as confirmed resolution.

ok = not manager.is_resolved(
    "Nếu đã khắc phục được lỗi thì làm gì tiếp?"
)

passed += int(ok)

total += 1

print("Test 10:", "PASS" if ok else "FAIL")

print("\n" + "=" * 60)

print(f"TESTS PASSED: {passed}/{total}")

print("=" * 60)
