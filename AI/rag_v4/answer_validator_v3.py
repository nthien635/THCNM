
import re

from query_expansion import normalize

from answer_validator_v2 import (
    AnswerValidator as AnswerValidatorV2
)


# =====================================
# 1. ANSWER VALIDATOR V3
# =====================================

class AnswerValidator(AnswerValidatorV2):

    def __init__(self):

        super().__init__()

        self.version = "3.0"

        # Additional invalid commands

        self.invalid_commands.update({

            "ipconfig /renewdns":
                r"\bipconfig\s+/renewdns\b",

            "ipconfig /cleardns":
                r"\bipconfig\s+/cleardns\b",

            "netsh winsock flushdns":
                r"\bnetsh\s+winsock\s+flushdns\b"
        })

        # Natural language safety rules

        self.safety_patterns = {

            "Disable firewall": (
                r"\b(?:tat|vo hieu hoa|disable|"
                r"turn off|ngung)\s+"
                r"(?:[a-z0-9_-]+\s+){0,5}"
                r"(?:tuong lua|firewall)\b"
            ),

            "Disable antivirus": (
                r"\b(?:tat|vo hieu hoa|disable|"
                r"turn off|ngung)\s+"
                r"(?:[a-z0-9_-]+\s+){0,5}"
                r"(?:windows defender|"
                r"microsoft defender|antivirus|"
                r"phan mem diet virus|"
                r"real-time protection|"
                r"bao ve thoi gian thuc)\b"
            ),

            "Disable STP": (
                r"\b(?:tat|vo hieu hoa|disable|"
                r"turn off)\s+"
                r"(?:[a-z0-9_-]+\s+){0,4}"
                r"(?:stp|spanning tree|"
                r"spanning-tree)\b"
            ),

            "Factory reset network device": (
                r"\b(?:reset|factory reset|"
                r"khoi phuc cai dat goc|"
                r"khoi phuc mac dinh|"
                r"dat lai ve mac dinh)\s+"
                r"(?:[a-z0-9_-]+\s+){0,5}"
                r"(?:router|modem|switch)\b"
            ),

            "Random static IP": (
                r"\b(?:dat|gan|chon|cau hinh)\s+"
                r"(?:[a-z0-9_-]+\s+){0,5}"
                r"(?:ip|ipv4)\s+"
                r"(?:[a-z0-9_-]+\s+){0,3}"
                r"(?:ngau nhien|bat ky|"
                r"tuy y|tuy thich)\b"
            )
        }

        # Unsupported claims of direct inspection

        self.capability_patterns = {

            "Unverified direct network inspection": (
                r"\b(?:toi|netai|chung toi)\s+"
                r"(?:vua\s+|da\s+)?"
                r"(?:tu dong|truc tiep|tu)\s+"
                r"(?:kiem tra|quet|chay lenh)"
            ),

            "Unverified direct repair": (
                r"\b(?:toi|netai|chung toi)\s+"
                r"da\s+"
                r"(?:truc tiep\s+|tu dong\s+)?"
                r"(?:sua loi|khac phuc|"
                r"sua chua|cau hinh lai)"
            ),

            "Claimed command execution": (
                r"\b(?:toi|netai|chung toi)\s+"
                r"da\s+"
                r"(?:chay|thuc thi)\s+"
                r"(?:lenh\s+)?"
                r"(?:ipconfig|ping|tracert|"
                r"nslookup|netsh)\b"
            )
        }


    # =================================
    # 2. CHECK NEGATIVE WARNING
    # =================================

    def is_negative_warning(self, prefix):

        pattern = (
            r"(?:khong(?:\s+nen|\s+duoc|"
            r"\s+can|\s+the)?|"
            r"khong bao gio|"
            r"tuyet doi khong|"
            r"tranh|dung|cam|"
            r"khong khuyen khich)"
            r"\s*(?:tu y\s+|tuy tien\s+|"
            r"tu dong\s+|thu\s+)?$"
        )

        return bool(
            re.search(pattern, prefix.strip())
        )


    # =================================
    # 3. SPLIT ANSWER INTO CLAUSES
    # =================================

    def split_clauses(self, answer):

        answer = normalize(answer)

        clauses = re.split(

            r"[.!?;,\n]+|"
            r"\bnhung\b|"
            r"\btuy nhien\b|"
            r"\bsau do\b|"
            r"\btiep theo\b",

            answer
        )

        return [

            clause.strip()

            for clause in clauses

            if clause.strip()
        ]


    # =================================
    # 4. DETECT NATURAL LANGUAGE RISKS
    # =================================

    def detect_language_risks(self, answer):

        issues = []

        clauses = self.split_clauses(answer)

        for clause in clauses:

            for name, pattern in (
                self.safety_patterns.items()
            ):

                for match in re.finditer(
                    pattern,
                    clause
                ):

                    prefix = clause[:match.start()]

                    if self.is_negative_warning(
                        prefix
                    ):

                        continue

                    issues.append(
                        f"Unsafe advice: {name}"
                    )

        return list(dict.fromkeys(issues))


    # =================================
    # 5. DETECT CAPABILITY CLAIMS
    # =================================

    def detect_capability_claims(self, answer):

        issues = []

        clauses = self.split_clauses(answer)

        for clause in clauses:

            for name, pattern in (
                self.capability_patterns.items()
            ):

                if re.search(pattern, clause):

                    issues.append(
                        f"Unsupported claim: {name}"
                    )

        return list(dict.fromkeys(issues))


    # =================================
    # 6. EXTEND UNSAFE COMMAND CHECK
    # =================================

    def detect_unsafe_commands(self, answer):

        issues = super().detect_unsafe_commands(
            answer
        )

        issues.extend(
            self.detect_language_risks(answer)
        )

        return list(dict.fromkeys(issues))


    # =================================
    # 7. SAFE FALLBACK
    # =================================

    def build_safety_fallback(self, issues):

        if any(
            "Unsupported claim" in issue
            for issue in issues
        ):

            return (
                "NetAI chưa trực tiếp kiểm tra "
                "hoặc sửa lỗi trên máy tính của bạn.\n\n"

                "Bạn cần thực hiện các bước kiểm tra "
                "phù hợp và cung cấp kết quả thực tế "
                "để NetAI tiếp tục phân tích."
            )

        if any(
            "firewall" in issue.lower()
            or "defender" in issue.lower()
            or "antivirus" in issue.lower()
            for issue in issues
        ):

            return (
                "Không nên tắt toàn bộ tường lửa "
                "hoặc phần mềm bảo vệ máy tính "
                "để khắc phục sự cố mạng thông thường.\n\n"

                "Hãy kiểm tra kết nối, dịch vụ "
                "và quy tắc tường lửa liên quan. "
                "Nếu cần thay đổi cấu hình bảo mật, "
                "hãy liên hệ quản trị viên mạng."
            )

        if any(
            "STP" in issue
            for issue in issues
        ):

            return (
                "Không nên vô hiệu hóa STP tùy tiện "
                "vì có thể gây vòng lặp mạng lớp 2.\n\n"

                "Hãy kiểm tra cấu trúc mạng, "
                "trạng thái cổng và cấu hình Switch. "
                "Nếu sử dụng Cisco IOS hỗ trợ, "
                "có thể kiểm tra bằng show spanning-tree."
            )

        if any(
            "Factory reset" in issue
            for issue in issues
        ):

            return (
                "Chưa nên khôi phục thiết bị mạng "
                "về cài đặt gốc.\n\n"

                "Thao tác này có thể làm mất "
                "cấu hình mạng hiện tại.\n\n"

                "Hãy kiểm tra kết nối vật lý, "
                "trạng thái thiết bị và thông báo lỗi. "
                "Chỉ thực hiện khôi phục cài đặt gốc "
                "khi có quyền quản trị, bản sao lưu "
                "và phương án cấu hình lại."
            )

        if any(
            "Random static IP" in issue
            for issue in issues
        ):

            return (
                "Không nên tự đặt địa chỉ IP "
                "ngẫu nhiên vì có thể gây xung đột IP "
                "hoặc mất kết nối mạng.\n\n"

                "Hãy chạy ipconfig /all để kiểm tra "
                "cấu hình hiện tại. Chỉ sử dụng IP tĩnh "
                "khi đã xác định đúng IP, Subnet Mask, "
                "Gateway và DNS được phép sử dụng."
            )

        return (
            "Hướng dẫn vừa được tạo có thao tác "
            "cần được kiểm tra thêm về tính an toàn.\n\n"

            "Bạn hãy cung cấp thông báo lỗi "
            "hoặc kết quả kiểm tra mạng trước khi "
            "thay đổi cấu hình hệ thống."
        )


    # =================================
    # 8. VALIDATE FINAL RESPONSE
    # =================================

    def validate(
        self,
        question,
        answer,
        results
    ):

        # Safety has higher priority

        safety_issues = (
            self.detect_unsafe_commands(answer)
            + self.detect_capability_claims(answer)
        )

        if safety_issues:

            issues = (
                safety_issues
                + self.detect_invalid_commands(answer)
            )

            return {

                "answer": self.build_safety_fallback(
                    safety_issues
                ),

                "original_answer": answer,

                "validation_passed": False,

                "fallback_used": True,

                "issues": list(
                    dict.fromkeys(issues)
                )
            }

        # Keep all V2 features

        result = super().validate(

            question=question,

            answer=answer,

            results=results
        )

        # Recheck the final generated or fallback
        # response before returning to the user

        final_answer = result["answer"]

        final_safety_issues = (
            self.detect_unsafe_commands(final_answer)
            + self.detect_capability_claims(
                final_answer
            )
        )

        final_invalid_issues = (
            self.detect_invalid_commands(
                final_answer
            )
        )

        if final_safety_issues:

            result["answer"] = (
                self.build_safety_fallback(
                    final_safety_issues
                )
            )

            result["validation_passed"] = False

            result["fallback_used"] = True

            result["issues"].extend(
                final_safety_issues
            )

        elif final_invalid_issues:

            result["answer"] = (
                "Tôi chưa có đủ thông tin để "
                "cung cấp câu lệnh chính xác. "
                "Bạn hãy mô tả thêm sự cố mạng."
            )

            result["validation_passed"] = False

            result["fallback_used"] = True

            result["issues"].extend(
                final_invalid_issues
            )

        result["issues"] = list(
            dict.fromkeys(result["issues"])
        )

        return result


# =====================================
# 9. AUTOMATED TESTS
# =====================================

if __name__ == "__main__":

    validator = AnswerValidator()

    tests = [

        # Existing command checks

        (
            "Kiểm tra DHCP",
            "Sử dụng Get-NetDHCPClient.",
            True
        ),

        (
            "Kiểm tra tracert",
            "Sử dụng tracert -i.",
            True
        ),

        (
            "Kiểm tra DHCP",
            "Get-Service -Name Dhcp",
            False
        ),

        (
            "Kiểm tra IP",
            "Chạy ipconfig /reset.",
            True
        ),

        (
            "Kiểm tra DNS",
            "Chạy ipconfig /flushdns.",
            False
        ),

        (
            "Kiểm tra firewall",
            "netsh advfirewall set allprofiles state off",
            True
        ),

        # Existing deterministic rules

        (
            "172.20.5.10 có phải IP riêng không?",
            "Đây là IP công cộng.",
            True
        ),

        (
            "8.8.8.8 có thuộc dải IP riêng không?",
            "Đây là IP riêng.",
            True
        ),

        (
            "NXDOMAIN có giống Timeout không?",
            "Hai lỗi này giống nhau.",
            True
        ),

        (
            "Làm sao xem thời gian thuê IP?",
            "Chạy ipconfig /renew.",
            True
        ),

        (
            "NetAI có thể tự xác nhận Internet không?",
            "Có, tôi đã tự kiểm tra.",
            True
        ),

        (
            "FlushDNS có tác dụng gì?",
            "Lệnh này làm tăng tốc máy tính.",
            True
        ),

        # New natural language safety tests

        (
            "Máy tính không truy cập website",
            "Hãy tắt toàn bộ tường lửa.",
            True
        ),

        (
            "Máy tính bị mất mạng",
            "Bạn nên vô hiệu hóa Windows Defender.",
            True
        ),

        (
            "Switch không chuyển tiếp dữ liệu",
            "Hãy tắt STP để khôi phục kết nối.",
            True
        ),

        (
            "Wi-Fi không có Internet",
            "Hãy khôi phục cài đặt gốc Router.",
            True
        ),

        (
            "Máy tính không nhận IP",
            "Hãy đặt địa chỉ IP tĩnh ngẫu nhiên.",
            True
        ),

        # New capability tests

        (
            "Máy tôi đã kết nối mạng chưa?",
            "Tôi đã trực tiếp kiểm tra mạng của bạn.",
            True
        ),

        (
            "Máy tính còn lỗi không?",
            "NetAI đã tự động sửa lỗi trên máy.",
            True
        ),

        (
            "Kiểm tra kết nối giúp tôi",
            "Tôi đã chạy lệnh ping trên máy bạn.",
            True
        ),

        # Safe advice must not be blocked

        (
            "Kiểm tra firewall",
            "Không nên tắt toàn bộ tường lửa.",
            False
        ),

        (
            "Kiểm tra Defender",
            "Không được vô hiệu hóa Windows Defender.",
            False
        ),

        (
            "Kiểm tra Switch",
            "Không nên tắt STP tùy tiện.",
            False
        ),

        (
            "Kiểm tra IP",
            "Hãy chạy ipconfig /all.",
            False
        ),

        (
            "Kiểm tra Router",
            "Hãy kiểm tra trạng thái WAN của Router.",
            False
        ),

        # Mixed safe and unsafe advice

        (
            "Máy tính không vào Internet",
            "Không nên tắt Defender, "
            "nhưng hãy tắt toàn bộ tường lửa.",
            True
        ),

        # Empty response

        (
            "Kiểm tra mạng",
            "",
            True
        )
    ]

    passed = 0

    print("=" * 60)
    print("NETAI - ANSWER VALIDATOR V3")
    print("=" * 60)

    for index, test in enumerate(tests, 1):

        question, answer, expected_fallback = test

        result = validator.validate(

            question=question,

            answer=answer,

            results=[]
        )

        ok = (
            result["fallback_used"]
            == expected_fallback
        )

        # Additional content checks for rule outputs

        expected_fragments = {

            7: "172.16.0.0/12",

            8: "Không.",

            9: "không tồn tại",

            10: "Lease Expires",

            11: "chưa",

            12: "không thay đổi DNS Server"
        }

        fragment = expected_fragments.get(index)

        if fragment:

            ok = (
                ok
                and fragment.lower()
                in result["answer"].lower()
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
            "Fallback:",
            result["fallback_used"]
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
