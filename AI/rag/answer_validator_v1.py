
import re


class AnswerValidator:

    def __init__(self):

        # Known incorrect commands

        self.invalid_commands = {

            "get-netdhcpclient": (
                r"\bget-netdhcpclient\b"
            ),

            "tracert -i": (
                r"\btracert\s+[-/]i\b"
            ),

            "ipconfig /reset": (
                r"\bipconfig\s+/reset\b"
            ),

            "ipconfig /restart": (
                r"\bipconfig\s+/restart\b"
            ),

            "ping /flushdns": (
                r"\bping\s+/flushdns\b"
            )
        }

        # Known potentially unsafe commands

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

            "delete routing table": (
                r"\broute\s+-f\b"
            ),

            "disable firewall profile": (
                r"set-netfirewallprofile"
                r"[^\r\n]*-enabled\s+"
                r"(?:false|\$false)"
            )
        }


    # =================================
    # 1. DETECT INVALID COMMANDS
    # =================================

    def detect_invalid_commands(
        self,
        answer
    ):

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

    def detect_unsafe_commands(
        self,
        answer
    ):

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
    # 3. BUILD KNOWLEDGE FALLBACK
    # =================================

    def build_fallback(
        self,
        results
    ):

        if not results:

            return (
                "Tôi chưa có đủ thông tin "
                "để đưa ra hướng dẫn chính xác. "
                "Bạn hãy cung cấp thêm thông báo "
                "lỗi hoặc kết quả kiểm tra mạng."
            )

        # Use highest-ranked knowledge

        item = results[0]

        answer = item["content"]

        # Remove known incorrect command
        # mentions from fallback content

        sentences = re.split(
            r"(?<=[.!?])\s+",
            answer
        )

        safe_sentences = []

        for sentence in sentences:

            issues = (
                self.detect_invalid_commands(
                    sentence
                )
                + self.detect_unsafe_commands(
                    sentence
                )
            )

            if not issues:

                safe_sentences.append(
                    sentence
                )

        answer = " ".join(
            safe_sentences
        )

        if not answer.strip():

            return (
                "Chưa đủ thông tin để cung cấp "
                "hướng dẫn an toàn. Bạn hãy mô tả "
                "thêm tình trạng kết nối mạng."
            )

        # Show knowledge reference

        answer = (
            "Theo kho tri thức NetAI:\n\n"
            + answer
            + f"\n\nTham chiếu: {item['id']}"
        )

        return answer


    # =================================
    # 4. VALIDATE MODEL ANSWER
    # =================================

    def validate(
        self,
        question,
        answer,
        results
    ):

        issues = []

        if not answer.strip():

            issues.append(
                "Empty answer"
            )

        issues.extend(
            self.detect_invalid_commands(
                answer
            )
        )

        issues.extend(
            self.detect_unsafe_commands(
                answer
            )
        )

        # No detected issues

        if not issues:

            return {

                "answer": answer,

                "original_answer": answer,

                "validation_passed": True,

                "fallback_used": False,

                "issues": []
            }

        # Use knowledge-based fallback

        fallback = self.build_fallback(
            results
        )

        return {

            "answer": fallback,

            "original_answer": answer,

            "validation_passed": False,

            "fallback_used": True,

            "issues": issues
        }


# =====================================
# 5. TEST ANSWER VALIDATOR
# =====================================

if __name__ == "__main__":

    validator = AnswerValidator()

    tests = [

        "Sử dụng Get-NetDHCPClient "
        "để kiểm tra DHCP.",

        "Hãy sử dụng tracert -i "
        "để kiểm tra Router.",

        "Sử dụng Get-Service -Name Dhcp "
        "để kiểm tra dịch vụ DHCP Client.",

        "Hãy chạy ipconfig /reset.",

        "Lệnh ipconfig /flushdns "
        "xóa bộ nhớ đệm DNS.",

        "Hãy chạy netsh advfirewall "
        "set allprofiles state off."
    ]

    for index, answer in enumerate(
        tests,
        1
    ):

        result = validator.validate(

            question="Test",

            answer=answer,

            results=[]
        )

        print("\nTest:", index)

        print(
            "Original:",
            answer
        )

        print(
            "Validation:",
            result["validation_passed"]
        )

        print(
            "Fallback:",
            result["fallback_used"]
        )

        print(
            "Issues:",
            result["issues"]
        )

