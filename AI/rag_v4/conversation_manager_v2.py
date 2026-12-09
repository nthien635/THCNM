
import re
import ipaddress

from query_expansion import normalize
from network_output_parser import answer_ipconfig


class ConversationManager:

    VERSION = "1.0"

    # =================================
    # 1. EXTRACT VALID IPV4
    # =================================

    def extract_address(self, text, labels):

        pattern = (
            rf"\b(?:{labels})\b"
            r"[\s:=.-]*"
            r"(?:(?:la|address)\s+)?"
            r"((?:\d{1,3}\.){3}\d{1,3})"
            r"(?!\d|\.\d)"
        )

        match = re.search(pattern, text)

        if not match:
            return None

        try:
            return str(
                ipaddress.IPv4Address(
                    match.group(1)
                )
            )

        except ValueError:
            return None


    # =================================
    # 2. DETECT RESOLVED ISSUE
    # =================================

    def is_resolved(self, question):

        q = normalize(question)

        negative = [
            "chua khac phuc",
            "chua sua",
            "van loi",
            "van khong",
            "khong thanh cong",
            "neu",
            "gia su"
        ]

        if "?" in q or any(
            phrase in q for phrase in negative
        ):
            return False

        positive = [
            "da khac phuc duoc loi",
            "da sua duoc loi",
            "da het loi",
            "da khac phuc thanh cong",
            "website truy cap binh thuong",
            "da truy cap duoc internet",
            "internet da hoat dong binh thuong",
            "da vao mang duoc"
        ]

        return any(
            phrase in q for phrase in positive
        )


    # =================================
    # 3. DETECT INTERNET PROBLEM
    # =================================

    def is_internet_problem(self, question):

        q = normalize(question)

        phrases = [
            "khong truy cap duoc internet",
            "khong truy cap internet",
            "khong co internet",
            "khong mo duoc website",
            "khong vao duoc mang",
            "khong vao mang",
            "mat internet",
            "mat mang"
        ]

        return any(
            phrase in q for phrase in phrases
        )


    # =================================
    # 4. EXTRACT CONVERSATION STATE
    # =================================

    def build_state(self, history, question):

        state = {
            "problem": None,
            "connection": None,
            "ipv4": None,
            "gateway": None,
            "gateway_ping": None,
            "external_ping": None,
            "dns_status": None,
            "resolved": False,
            "printer_related": False
        }

        # Only use information from users.
        # Do not treat AI-generated text as facts.

        user_messages = [

            item.get("content", "")

            for item in history

            if item.get("role") == "user"
        ]

        user_messages.append(question)

        for message in user_messages:

            q = normalize(message)

            if self.is_internet_problem(message):

                state["problem"] = "internet"
                state["resolved"] = False

            if "wifi" in q or "wi-fi" in q:

                state["connection"] = "Wi-Fi"

            elif "ethernet" in q:

                state["connection"] = "Ethernet"

            if "may in" in q or "printer" in q:

                state["printer_related"] = True

            ipv4 = self.extract_address(
                q,
                r"ipv4|dia chi ip|ip"
            )

            gateway = self.extract_address(
                q,
                r"default gateway|gateway"
            )

            if ipv4:
                state["ipv4"] = ipv4

            if gateway:
                state["gateway"] = gateway

            # Recognize reported ping results

            if "ping" in q:

                failed = any(
                    phrase in q
                    for phrase in [
                        "khong thanh cong",
                        "that bai",
                        "timed out",
                        "timeout",
                        "unreachable",
                        "khong ping duoc"
                    ]
                )

                successful = any(
                    phrase in q
                    for phrase in [
                        "thanh cong",
                        "co phan hoi",
                        "ping duoc",
                        "reply from"
                    ]
                )

                if failed:

                    # Mixed results need clarification.
                    # Do not assume both targets failed.

                    if "gateway" in q:
                        state["gateway_ping"] = None

                    if "8.8.8.8" in q:
                        state["external_ping"] = None

                elif successful and "?" not in q:

                    if (
                        "gateway" in q
                        or (
                            state["gateway"]
                            and state["gateway"] in q
                        )
                    ):
                        state["gateway_ping"] = "success"

                    if "8.8.8.8" in q:
                        state["external_ping"] = "success"

            # Recognize reported DNS timeout

            if (
                "dns request timed out" in q
                or (
                    "nslookup" in q
                    and (
                        "timeout" in q
                        or "timed out" in q
                    )
                )
            ):

                if "?" not in q:
                    state["dns_status"] = "timeout"

            elif (
                "nslookup" in q
                and (
                    "tra ve dia chi ip" in q
                    or "thanh cong" in q
                )
                and "khong" not in q
                and "?" not in q
            ):

                state["dns_status"] = "success"

            if self.is_resolved(message):

                state["resolved"] = True

        return state


    # =================================
    # 5. BUILD STRUCTURED CONTEXT
    # =================================

    def build_context(self, state):

        lines = [
            "THÔNG TIN DO NGƯỜI DÙNG CUNG CẤP:"
        ]

        if state["problem"] == "internet":

            lines.append(
                "- Sự cố truy cập Internet."
            )

        if state["connection"]:

            lines.append(
                f"- Kết nối: {state['connection']}"
            )

        if state["ipv4"]:

            lines.append(
                f"- IPv4: {state['ipv4']}"
            )

        if state["gateway"]:

            lines.append(
                f"- Gateway: {state['gateway']}"
            )

        if state["gateway_ping"] == "success":

            lines.append(
                "- Người dùng báo ping Gateway "
                "thành công."
            )

        if state["external_ping"] == "success":

            lines.append(
                "- Người dùng báo ping 8.8.8.8 "
                "thành công."
            )

        if state["dns_status"] == "timeout":

            lines.append(
                "- Truy vấn DNS báo timeout."
            )

        if state["dns_status"] == "success":

            lines.append(
                "- Người dùng báo truy vấn DNS "
                "thành công."
            )

        if state["resolved"]:

            lines.append(
                "- Người dùng báo đã khắc phục sự cố."
            )

        if len(lines) == 1:
            return ""

        lines.extend([

            "",
            "Không yêu cầu lặp lại các bước "
            "đã hoàn thành.",

            "Chỉ đề xuất bước tiếp theo phù hợp.",

            "Không tự xác nhận kết quả "
            "ngoài thông tin người dùng cung cấp."
        ])

        return "\n".join(lines)


    # =================================
    # 6. FILTER IRRELEVANT KNOWLEDGE
    # =================================

    def filter_knowledge(self, results, state):

        if state["printer_related"]:
            return results

        filtered = []

        for item in results:

            title = normalize(
                item.get("title", "")
            )

            if (
                item.get("id") == "NET070"
                or "may in" in title
                or "printer" in title
            ):
                continue

            filtered.append(item)

        return filtered


    # =================================
    # 7. CONTEXT-AWARE ANSWER RULES
    # =================================

    def guided_answer(self, question, state):

        # Network Output Parser V1

        # Network Output Parser V2

        from network_output_parser_v2 import analyze_network_input

        parsed_v2 = analyze_network_input(question)

        if parsed_v2 is not None:

            return parsed_v2

        # Network Output Parser V1

        parsed_answer = answer_ipconfig(question)

        if parsed_answer is not None:

            return (
                "ipconfig_parser",
                parsed_answer
            )


        q = normalize(question)

        # Rule 1: User reports problem resolved

        if self.is_resolved(question):

            return (
                "resolved",
                "Theo thông tin bạn cung cấp, "
                "sự cố đã được khắc phục.\n\n"
                "Nếu kết nối hiện hoạt động ổn định, "
                "bạn không cần tiếp tục thay đổi "
                "cấu hình mạng.\n\n"
                "Nếu lỗi xuất hiện trở lại, "
                "hãy cung cấp thông báo lỗi mới."
            )

        # Rule 2: User reports DNS timeout

        if (
            "nslookup" in q
            and state["dns_status"] == "timeout"
            and "?" not in q
            and (
                "timed out" in q
                or "timeout" in q
            )
        ):

            introduction = (
                "DNS request timed out nghĩa là "
                "máy tính không nhận được phản hồi "
                "DNS trong thời gian chờ.\n\n"
            )

            if (
                state["gateway_ping"] == "success"
                and state["external_ping"] == "success"
            ):

                introduction += (
                    "Bạn đã ping Gateway và 8.8.8.8 "
                    "thành công. Vì vậy, nên ưu tiên "
                    "kiểm tra dịch vụ DNS.\n\n"
                )

            return (
                "dns_timeout",

                introduction +

                "1. Kiểm tra DNS Server đang sử dụng.\n"

                "2. Nếu chính sách mạng cho phép, "
                "thử truy vấn qua DNS khác:\n\n"

                "nslookup google.com 8.8.8.8\n\n"

                "3. Gửi kết quả để xác định "
                "bước xử lý tiếp theo."
            )

        # Rule 3: IP connectivity works,
        # but domain or website fails

        website_problem = any(
            phrase in q
            for phrase in [
                "khong mo duoc",
                "khong truy cap",
                "khong vao duoc"
            ]
        )

        if (
            "ping" in q
            and state["gateway_ping"] == "success"
            and state["external_ping"] == "success"
            and website_problem
            and "?" not in q
        ):

            return (
                "check_dns",

                "Kết quả ping cho thấy máy tính "
                "có thể liên lạc với Gateway "
                "và địa chỉ 8.8.8.8.\n\n"

                "Tuy nhiên, điều này chưa chứng minh "
                "mọi dịch vụ Internet đều hoạt động.\n\n"

                "Bước tiếp theo là kiểm tra "
                "phân giải DNS:\n\n"

                "nslookup google.com\n\n"

                "Bạn hãy gửi kết quả lệnh này."
            )

        # Rule 4: User reports IP and Gateway

        current_ip = self.extract_address(
            q,
            r"ipv4|dia chi ip|ip"
        )

        current_gateway = self.extract_address(
            q,
            r"default gateway|gateway"
        )

        if (
            current_ip
            and current_gateway
            and "ipconfig" in q
            and "?" not in q
            and state["problem"] == "internet"
            and state["gateway_ping"] != "success"
        ):

            return (
                "check_connectivity",

                f"Bạn đã cung cấp IPv4: {current_ip} "
                f"và Gateway: {current_gateway}.\n\n"

                "Tiếp theo, hãy kiểm tra khả năng "
                "liên lạc với Gateway và một "
                "địa chỉ IP bên ngoài:\n\n"

                f"ping {current_gateway}\n"

                "ping 8.8.8.8\n\n"

                "Hãy gửi kết quả của hai lệnh. "
                "Chưa cần thay đổi địa chỉ IP."
            )

        return None


    # =================================
    # 8. CHECK ANSWER RELEVANCE
    # =================================

    def check_relevance(self, answer, state):

        text = normalize(answer)

        if (
            not state["printer_related"]
            and (
                "may in" in text
                or "printer" in text
            )
        ):

            return "Irrelevant printer advice"

        return None
