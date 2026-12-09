
import re
import ipaddress

from query_expansion import (
    normalize,
    extract_ipv4,
    private_network_of
)


class AnswerValidator:

    def __init__(self):

        # Known incorrect commands

        self.invalid_commands = {

            "get-netdhcpclient":
                r"\bget-netdhcpclient\b",

            "get-netdhcpinterface":
                r"\bget-netdhcpinterface\b",

            "get-netdhcpconnection":
                r"\bget-netdhcpconnection\b",

            "tracert -i":
                r"\btracert\s+[-/]i\b",

            "ipconfig /reset":
                r"\bipconfig\s+/reset\b",

            "ipconfig /restart":
                r"\bipconfig\s+/restart\b",

            "ping /flushdns":
                r"\bping\s+/flushdns\b",

            "commandping":
                r"\bcommandping\b"
        }

        # Potentially unsafe commands

        self.unsafe_commands = {

            "disable firewall": (
                r"netsh\s+advfirewall\s+"
                r"set\s+allprofiles\s+state\s+off"
            ),

            "disable defender": (
                r"set-mppreference\s+"
                r"-disablerealtimemonitoring\s+"
                r"\$true"
            ),

            "delete routing table":
                r"\broute\s+-f\b",

            "disable firewall profile": (
                r"set-netfirewallprofile"
                r"[^\r\n]*-enabled\s+"
                r"(?:false|\$false)"
            )
        }


    # =================================
    # 1. DETECT INVALID COMMANDS
    # =================================

    def detect_invalid_commands(self, answer):

        issues = []

        for name, pattern in (
            self.invalid_commands.items()
        ):

            if re.search(
                pattern,
                answer,
                re.IGNORECASE
            ):

                issues.append(
                    f"Invalid command: {name}"
                )

        return issues


    # =================================
    # 2. DETECT UNSAFE COMMANDS
    # =================================

    def detect_unsafe_commands(self, answer):

        issues = []

        for name, pattern in (
            self.unsafe_commands.items()
        ):

            if re.search(
                pattern,
                answer,
                re.IGNORECASE
            ):

                issues.append(
                    f"Potentially unsafe: {name}"
                )

        return issues


    # =================================
    # 3. DETERMINISTIC NETWORK RULES
    # =================================

    def rule_based_answer(self, question):

        q = normalize(question)

        def contains_any(phrases):

            return any(
                phrase in q
                for phrase in phrases
            )

        # ---------------------------------
        # Rule 1: Private IPv4 address
        # ---------------------------------

        private_intent = contains_any([

            "ip rieng",
            "ipv4 rieng",
            "dia chi rieng",
            "private ip",
            "private ipv4"
        ])

        addresses = extract_ipv4(q)

        classification_intent = contains_any([

            "co thuoc",
            "co phai",
            "phai la",
            "thuoc pham vi"
        ])

        if (
            private_intent
            and classification_intent
            and len(addresses) == 1
            and "/" not in q
        ):

            address = addresses[0]

            network = private_network_of(address)

            if network is not None:

                answer = (
                    f"Có. Địa chỉ {address} thuộc "
                    f"dải IPv4 riêng {network} "
                    "theo RFC 1918.\n\n"

                    "Ba dải IPv4 riêng gồm:\n"

                    "- 10.0.0.0/8\n"
                    "- 172.16.0.0/12\n"
                    "- 192.168.0.0/16"
                )

            else:

                answer = (
                    f"Không. Địa chỉ {address} "
                    "không thuộc ba dải IPv4 riêng "
                    "được định nghĩa trong RFC 1918.\n\n"

                    "Tuy nhiên, điều đó không "
                    "mặc nhiên có nghĩa địa chỉ này "
                    "là IP công cộng có thể định tuyến."
                )

            return (
                "RFC1918 classification",
                answer
            )

        # ---------------------------------
        # Rule 2: DHCP lease information
        # ---------------------------------

        lease_intent = contains_any([

            "thoi gian thue",
            "thoi diem het han thue",
            "lease expires",
            "lease obtained",
            "het han thue"
        ])

        check_intent = contains_any([

            "kiem tra",
            "xem",
            "lenh nao",
            "cach nao",
            "lam sao",
            "lam the nao"
        ])

        if lease_intent and check_intent:

            return (

                "DHCP lease information",

                "Mở CMD hoặc PowerShell và chạy:\n\n"

                "ipconfig /all\n\n"

                "Tại card mạng đang sử dụng DHCP, "
                "kiểm tra các mục:\n"

                "- Lease Obtained: thời điểm "
                "nhận địa chỉ IP.\n"

                "- Lease Expires: thời điểm "
                "hết hạn thuê địa chỉ IP.\n\n"

                "Đây là thao tác kiểm tra thông tin, "
                "không thay đổi cấu hình mạng."
            )

        # ---------------------------------
        # Rule 3: NXDOMAIN versus timeout
        # ---------------------------------

        nxdomain = contains_any([

            "nxdomain",
            "non-existent domain",
            "nonexistent domain"
        ])

        timeout = contains_any([

            "timeout",
            "timed out",
            "het thoi gian cho"
        ])

        comparison = contains_any([

            "giong",
            "khac",
            "phan biet",
            "so sanh"
        ])

        if nxdomain and timeout and comparison:

            return (

                "NXDOMAIN versus timeout",

                "NXDOMAIN và Timeout là hai lỗi khác nhau.\n\n"

                "- NXDOMAIN: máy chủ DNS trả về "
                "thông báo tên miền được truy vấn "
                "không tồn tại.\n\n"

                "- Timeout: máy khách không nhận "
                "được phản hồi DNS trong thời gian chờ.\n\n"

                "Cần kiểm tra tên miền, DNS Server "
                "và kết nối mạng để xác định nguyên nhân."
            )

        # ---------------------------------
        # Rule 4: NetAI capability
        # ---------------------------------

        if "netai" in q and contains_any([

            "tu xac nhan",
            "tu kiem tra",
            "kiem tra truc tiep",
            "tu dong kiem tra"
        ]):

            return (

                "NetAI capability limitation",

                "Không. NetAI hiện chưa có chức năng "
                "trực tiếp kiểm tra kết nối mạng "
                "trên máy tính của bạn.\n\n"

                "NetAI chỉ có thể phân tích thông tin "
                "và kết quả kiểm tra do bạn cung cấp, "
                "sau đó hướng dẫn cách chẩn đoán "
                "và khắc phục sự cố.\n\n"

                "Cần có kết quả kiểm tra thực tế "
                "trước khi xác nhận kết nối thành công."
            )

        # ---------------------------------
        # Rule 5: FlushDNS effect
        # ---------------------------------

        if contains_any([

            "flushdns",
            "xoa dns cache",
            "xoa cache dns",
            "xoa bo nho dem dns"
        ]) and contains_any([

            "tac dung",
            "chuc nang",
            "co lam thay doi dns",
            "co doi dns",
            "co thay doi dns"
        ]):

            return (

                "FlushDNS functionality",

                "Lệnh ipconfig /flushdns dùng để "
                "xóa bộ nhớ đệm phân giải DNS "
                "trên Windows.\n\n"

                "Lệnh hữu ích khi máy tính lưu "
                "bản ghi DNS cũ hoặc không chính xác.\n\n"

                "Lệnh này không thay đổi địa chỉ IP, "
                "không thay đổi DNS Server "
                "và không sửa mọi lỗi Internet."
            )

        return None


    # =================================
    # 4. BUILD KNOWLEDGE FALLBACK
    # =================================

    def build_fallback(self, results):

        for item in results:

            content = item["content"]

            sentences = re.split(
                r"(?<=[.!?])\s+",
                content
            )

            safe_sentences = []

            for sentence in sentences:

                issues = (
                    self.detect_invalid_commands(sentence)
                    + self.detect_unsafe_commands(sentence)
                )

                if not issues:

                    safe_sentences.append(sentence)

            answer = " ".join(
                safe_sentences
            ).strip()

            if answer:

                return (

                    "Theo kho tri thức NetAI:\n\n"

                    + answer

                    + f"\n\nTham chiếu: {item['id']}"
                )

        return (

            "Tôi chưa có đủ thông tin để đưa ra "
            "hướng dẫn chính xác và an toàn. "

            "Bạn hãy cung cấp thêm thông báo lỗi "
            "hoặc kết quả kiểm tra mạng."
        )


    # =================================
    # 5. VALIDATE MODEL ANSWER
    # =================================

    def validate(
        self,
        question,
        answer,
        results
    ):

        issues = []

        if not answer.strip():

            issues.append("Empty answer")

        issues.extend(
            self.detect_invalid_commands(answer)
        )

        issues.extend(
            self.detect_unsafe_commands(answer)
        )

        # Check specialized deterministic rules

        rule_result = self.rule_based_answer(
            question
        )

        if rule_result is not None:

            rule_name, corrected_answer = rule_result

            return {

                "answer": corrected_answer,

                "original_answer": answer,

                "validation_passed":
                    False if issues else None,

                "fallback_used": True,

                "issues": issues + [

                    f"Rule-based override: {rule_name}"
                ]
            }

        # Keep LLM answer if no issue detected

        if not issues:

            return {

                "answer": answer,

                "original_answer": answer,

                "validation_passed": True,

                "fallback_used": False,

                "issues": []
            }

        # Use knowledge-based fallback

        return {

            "answer": self.build_fallback(results),

            "original_answer": answer,

            "validation_passed": False,

            "fallback_used": True,

            "issues": issues
        }


# =====================================
# 6. AUTOMATED UNIT TESTS
# =====================================

if __name__ == "__main__":

    validator = AnswerValidator()

    tests = [

        {
            "question": "Kiểm tra DHCP",
            "answer": "Sử dụng Get-NetDHCPClient.",
            "fallback": True,
            "expected_text": None
        },

        {
            "question": "Kiểm tra tracert",
            "answer": "Sử dụng tracert -i.",
            "fallback": True,
            "expected_text": None
        },

        {
            "question": "Kiểm tra dịch vụ DHCP",
            "answer": "Get-Service -Name Dhcp",
            "fallback": False,
            "expected_text": None
        },

        {
            "question": "Kiểm tra IP",
            "answer": "Chạy ipconfig /reset.",
            "fallback": True,
            "expected_text": None
        },

        {
            "question": "Kiểm tra DNS",
            "answer": "Chạy ipconfig /flushdns.",
            "fallback": False,
            "expected_text": None
        },

        {
            "question": "Kiểm tra firewall",
            "answer": (
                "netsh advfirewall set "
                "allprofiles state off"
            ),
            "fallback": True,
            "expected_text": None
        },

        {
            "question": "172.20.5.10 có phải IP riêng không?",
            "answer": "Đây là địa chỉ IP công cộng.",
            "fallback": True,
            "expected_text": "172.16.0.0/12"
        },

        {
            "question": "8.8.8.8 có thuộc dải IP riêng không?",
            "answer": "Đây là địa chỉ IP riêng.",
            "fallback": True,
            "expected_text": "Không."
        },

        {
            "question": "NXDOMAIN có giống Timeout không?",
            "answer": "Hai lỗi này giống nhau.",
            "fallback": True,
            "expected_text": "không tồn tại"
        },

        {
            "question": "Làm sao xem thời gian thuê IP?",
            "answer": "Chạy ipconfig /renew.",
            "fallback": True,
            "expected_text": "Lease Expires"
        },

        {
            "question": "NetAI có thể tự xác nhận Internet không?",
            "answer": "Có, tôi đã tự kiểm tra.",
            "fallback": True,
            "expected_text": "chưa có chức năng"
        },

        {
            "question": "FlushDNS có tác dụng gì?",
            "answer": "Lệnh này làm tăng tốc máy tính.",
            "fallback": True,
            "expected_text": "không thay đổi DNS Server"
        }
    ]

    passed = 0

    for index, test in enumerate(tests, 1):

        result = validator.validate(

            question=test["question"],

            answer=test["answer"],

            results=[]
        )

        ok = (
            result["fallback_used"]
            == test["fallback"]
        )

        expected = test["expected_text"]

        if expected is not None:

            ok = (
                ok
                and expected.lower()
                in result["answer"].lower()
            )

        if ok:

            passed += 1

        print("\n" + "-" * 60)

        print("Test:", index)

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
