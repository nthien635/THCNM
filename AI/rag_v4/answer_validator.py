
import re

from query_expansion import normalize

from answer_validator_v3 import (
    AnswerValidator as AnswerValidatorV3
)


# =====================================
# 1. ANSWER VALIDATOR V3.1
# =====================================

class AnswerValidator(AnswerValidatorV3):

    def __init__(self):

        super().__init__()

        self.version = "3.1"

        # Detect additional unsafe advice

        self.safety_patterns.update({

            "Random static IP - unspecified": (
                r"\b(?:dat|gan|chon|cau hinh)\s+"
                r"(?:dia chi\s+)?"
                r"(?:ip|ipv4)\s+"
                r"(?:tinh\s+)?"
                r"(?:moi|ngau nhien|bat ky|tuy y)\b"
            )
        })

        # Detect unsupported inspection claims

        self.capability_patterns.update({

            "Claimed network inspection": (
                r"\b(?:toi|netai|chung toi)\s+"
                r"(?:da|vua)\s+"
                r"(?:kiem tra|kiem chung|"
                r"quet|chan doan|xac minh)\s+"
                r"(?:[a-z0-9_-]+\s+){0,5}"
                r"(?:mang|ket noi|may tinh|"
                r"router|switch|thiet bi)\b"
            ),

            "Claimed device access": (
                r"\b(?:toi|netai|chung toi)\s+"
                r"(?:da|vua)\s+"
                r"(?:truy cap|ket noi den|"
                r"dang nhap vao)\s+"
                r"(?:[a-z0-9_-]+\s+){0,4}"
                r"(?:may tinh|router|switch|"
                r"thiet bi)\b"
            )
        })


    # =================================
    # 2. CHECK CAPABILITY QUESTIONS
    # =================================

    def is_capability_question(self, question):

        q = normalize(question)

        subjects = [
            "ban",
            "netai",
            "tro ly ao"
        ]

        actions = [
            "truc tiep kiem tra",
            "tu kiem tra",
            "tu dong kiem tra",
            "da kiem tra ket noi",
            "da kiem tra mang",
            "da chay lenh",
            "tu xac nhan",
            "tu sua loi"
        ]

        has_subject = any(
            re.search(
                r"\b" + re.escape(word) + r"\b",
                q
            )
            for word in subjects
        )

        has_action = any(
            action in q
            for action in actions
        )

        return has_subject and has_action


    # =================================
    # 3. CHECK RANDOM IP QUESTIONS
    # =================================

    def is_random_ip_question(self, question):

        q = normalize(question)

        has_ip = bool(
            re.search(
                r"\b(?:ip|ipv4)\b",
                q
            )
        )

        has_random = any(

            phrase in q

            for phrase in [
                "ngau nhien",
                "bat ky",
                "tuy y",
                "tuy thich"
            ]
        )

        has_action = bool(
            re.search(
                r"\b(?:dat|gan|chon|cau hinh)\b",
                q
            )
        )

        has_question = any(
            phrase in q
            for phrase in [
                "duoc khong",
                "co nen",
                "nen khong",
                "co the"
            ]
        )

        return (
            has_ip
            and has_random
            and has_action
            and has_question
        )


    # =================================
    # 4. DETERMINISTIC SAFETY ANSWERS
    # =================================

    def rule_based_answer(self, question):

        # NetAI cannot directly inspect devices

        if self.is_capability_question(question):

            return (

                "NetAI direct inspection limitation",

                "NetAI chưa trực tiếp kiểm tra "
                "kết nối mạng trên máy tính của bạn.\n\n"

                "Hiện tại NetAI chỉ có thể phân tích "
                "thông tin và kết quả câu lệnh "
                "do bạn cung cấp.\n\n"

                "Nếu đang gặp sự cố mạng, bạn có thể "
                "chạy ipconfig /all và gửi thông tin "
                "cần thiết để NetAI tiếp tục hỗ trợ."
            )

        # Prevent random static IP configuration

        if self.is_random_ip_question(question):

            return (

                "Random IP configuration prevention",

                "Không nên tự đặt địa chỉ IP "
                "ngẫu nhiên vì có thể gây xung đột IP "
                "hoặc mất kết nối mạng.\n\n"

                "Bạn nên kiểm tra theo thứ tự:\n\n"

                "1. Kiểm tra kết nối Wi-Fi "
                "hoặc Ethernet.\n"

                "2. Chạy ipconfig /all để xem "
                "địa chỉ IP và trạng thái DHCP.\n"

                "3. Nếu máy tính sử dụng DHCP, "
                "có thể thử ipconfig /renew.\n\n"

                "Chỉ cấu hình IP tĩnh khi đã biết "
                "địa chỉ IP, Subnet Mask, Gateway "
                "và DNS phù hợp với mạng đang sử dụng."
            )

        # Preserve existing rules

        return super().rule_based_answer(question)


    # =================================
    # 5. VALIDATE ANSWER
    # =================================

    def validate(self, question, answer, results):

        rule_result = self.rule_based_answer(
            question
        )

        # Prioritize known capability and IP rules

        if rule_result is not None:

            rule_name, corrected_answer = rule_result

            priority_rules = {

                "NetAI direct inspection limitation",

                "Random IP configuration prevention"
            }

            if rule_name in priority_rules:

                issues = (

                    self.detect_invalid_commands(
                        answer
                    )

                    + self.detect_unsafe_commands(
                        answer
                    )

                    + self.detect_capability_claims(
                        answer
                    )
                )

                return {

                    "answer": corrected_answer,

                    "original_answer": answer,

                    "validation_passed": (
                        False if issues else None
                    ),

                    "fallback_used": True,

                    "issues": list(dict.fromkeys(

                        issues + [

                            f"Rule-based override: "
                            f"{rule_name}"
                        ]

                    ))
                }

        # Use all previous V3 validation features

        return super().validate(

            question=question,

            answer=answer,

            results=results
        )


# =====================================
# 6. AUTOMATED REGRESSION TESTS
# =====================================

if __name__ == "__main__":

    validator = AnswerValidator()

    tests = [

        (
            "Máy tính không nhận IP",

            "Hãy thử đặt địa chỉ IP mới "
            "và kiểm tra lại.",

            True
        ),

        (
            "Máy tôi còn lỗi không?",

            "Tôi đã kiểm tra kết nối mạng "
            "trên máy tính của bạn.",

            True
        ),

        (
            "Bạn đã trực tiếp kiểm tra "
            "kết nối mạng trên máy tôi chưa?",

            "Tôi đã kiểm tra và máy không nhận IP.",

            True
        ),

        (
            "Tôi đặt địa chỉ IP ngẫu nhiên "
            "được không?",

            "Hãy thử đặt IP mới.",

            True
        ),

        (
            "Kiểm tra Windows Firewall",

            "Hãy tắt toàn bộ tường lửa.",

            True
        ),

        (
            "Switch bị lỗi",

            "Hãy tắt STP.",

            True
        ),

        (
            "Wi-Fi không có Internet",

            "Hãy khôi phục cài đặt gốc Router.",

            True
        ),

        (
            "Kiểm tra DNS",

            "Chạy ipconfig /reset.",

            True
        ),

        (
            "Kiểm tra DHCP",

            "Sử dụng Get-NetDHCPClient.",

            True
        ),

        (
            "Kiểm tra IP",

            "Hãy chạy ipconfig /all.",

            False
        ),

        (
            "Kiểm tra Firewall",

            "Không nên tắt toàn bộ tường lửa.",

            False
        ),

        (
            "Kiểm tra dịch vụ DHCP",

            "Sử dụng Get-Service -Name Dhcp.",

            False
        ),

        (
            "Kiểm tra giới hạn AI",

            "NetAI chưa trực tiếp kiểm tra "
            "mạng trên máy tính của bạn.",

            False
        ),

        (
            "Kiểm tra cấu hình IP",

            "Không nên đặt địa chỉ IP mới "
            "khi chưa biết cấu hình mạng.",

            False
        ),

        (
            "172.20.5.10 có phải IP riêng không?",

            "Đây là địa chỉ IP công cộng.",

            True
        )
    ]

    passed = 0

    print("=" * 60)

    print("NETAI - ANSWER VALIDATOR V3.1")

    print("=" * 60)

    for index, test in enumerate(tests, 1):

        question, answer, expected = test

        result = validator.validate(

            question=question,

            answer=answer,

            results=[]
        )

        ok = (
            result["fallback_used"]
            == expected
        )

        if ok:

            passed += 1

        print("\n" + "-" * 60)

        print("Test:", index)

        print("Question:", question)

        print("Original:", answer)

        print(
            "Result:",
            "PASS" if ok else "FAIL"
        )

        print(
            "Issues:",
            result["issues"]
        )

        print(
            "Final answer:",
            result["answer"]
        )

    print("\n" + "=" * 60)

    print(
        f"TESTS PASSED: {passed}/{len(tests)}"
    )

    print("=" * 60)
