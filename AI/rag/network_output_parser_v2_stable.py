
import re
import ipaddress


VERSION = "2.0"

PROMPT = re.compile(
    r"[A-Za-z]:\\[^>\r\n]*>"
)

DOC_NETS = tuple(
    ipaddress.ip_network(x)
    for x in (
        "192.0.2.0/24",
        "198.51.100.0/24",
        "203.0.113.0/24"
    )
)


# =====================================
# 1. VALIDATE IP ADDRESS
# =====================================

def valid_ip(value):

    try:

        return ipaddress.ip_address(
            value.strip(",;()[]")
        )

    except ValueError:

        return None


def is_test_ip(value):

    ip = valid_ip(value or "")

    return (
        ip is not None
        and ip.version == 4
        and any(ip in n for n in DOC_NETS)
    )


# =====================================
# 2. PARSE PING OUTPUT
# =====================================

def parse_ping(text):

    headers = list(
        re.finditer(
            r"\bPinging\s+(.+?)\s+with\s+"
            r"\d+\s+bytes\s+of\s+data\s*:",
            text,
            re.I
        )
    )

    answers = []

    for i, h in enumerate(headers):

        target = h.group(1).strip()

        end = (
            headers[i + 1].start()
            if i + 1 < len(headers)
            else len(text)
        )

        block = text[h.end():end]

        lines = [
            f"Kết quả Ping: {target}"
        ]

        # Packet statistics

        stats = re.search(
            r"Packets\s*:\s*"
            r"Sent\s*=\s*(\d+)\s*,\s*"
            r"Received\s*=\s*(\d+)\s*,\s*"
            r"Lost\s*=\s*(\d+)\s*"
            r"\(\s*(\d+)%\s*loss\s*\)",
            block,
            re.I
        )

        if stats:

            sent, received, lost, loss = map(
                int,
                stats.groups()
            )

            lines.extend([

                f"- Gói tin gửi: {sent}",

                f"- Gói tin nhận: {received}",

                f"- Gói tin mất: {lost}",

                f"- Tỷ lệ mất gói tin: {loss}%"
            ])

        else:

            lines.append(
                "- Chưa có thống kê đầy đủ "
                "số gói tin."
            )

        # Round trip time

        rtt = re.search(
            r"Minimum\s*=\s*(<?\d+)ms\s*,\s*"
            r"Maximum\s*=\s*(<?\d+)ms\s*,\s*"
            r"Average\s*=\s*(<?\d+)ms",
            block,
            re.I
        )

        if rtt:

            lo, hi, avg = rtt.groups()

            lines.extend([

                f"- Độ trễ thấp nhất: {lo} ms",

                f"- Độ trễ cao nhất: {hi} ms",

                f"- Độ trễ trung bình: {avg} ms"
            ])

        # Detect timeout

        timeout = bool(
            re.search(
                r"Request timed out",
                block,
                re.I
            )
        )

        # Detect unreachable

        unreachable = bool(
            re.search(
                r"Destination "
                r"(?:host|net|network) unreachable",
                block,
                re.I
            )
        )

        # Detect actual Echo Reply

        echo = bool(
            re.search(
                r"Reply from\s+\S+.*?"
                r"\b(?:bytes=\d+|TTL=\d+|"
                r"time[=<]\d+)",
                block,
                re.I
            )
        )

        lines.append("")

        if unreachable:

            lines.append(
                "Có thông báo đích không thể "
                "tiếp cận (unreachable). "
                "Gói ICMP báo lỗi không chứng minh "
                "đích phản hồi Echo."
            )

        if timeout:

            lines.append(
                "Có gói không nhận được phản hồi "
                "trong thời gian chờ "
                "(Request timed out)."
            )

        if echo:

            lines.append(
                "Có phản hồi Echo. Máy tính có "
                "thể liên lạc với đích tại "
                "thời điểm kiểm tra."
            )

        elif stats and received == 0:

            lines.append(
                "Không nhận được phản hồi "
                "theo thống kê."
            )

        elif not (timeout or unreachable):

            lines.append(
                "Chưa đủ bằng chứng xác nhận "
                "phản hồi Echo."
            )

        # Recognize documentation IP

        ip_match = re.search(
            r"\[([^]]+)\]",
            target
        )

        target_ip = (
            ip_match.group(1)
            if ip_match
            else target
        )

        if is_test_ip(target_ip):

            lines.extend([

                "",

                "Địa chỉ đích thuộc dải IP "
                "dành cho tài liệu và kiểm thử "
                "(TEST-NET).",

                "Ping địa chỉ này thất bại "
                "không chứng minh máy tính "
                "bị mất Internet."
            ])

        else:

            lines.append(
                "Không thể kết luận toàn bộ "
                "kết nối Internet hoặc DNS "
                "chỉ từ kết quả Ping."
            )

        answers.append(
            "\n".join(lines)
        )

    return answers


# =====================================
# 3. PARSE NSLOOKUP OUTPUT
# =====================================

def parse_dns(block):

    # Check for actual output

    if not re.search(

        r"\bServer\s*:|"
        r"DNS request timed out|"
        r"Non-existent domain|"
        r"\bNXDOMAIN\b|"
        r"\bSERVFAIL\b|"
        r"Server failed|Query refused",

        block,

        re.I
    ):

        return None

    if not re.search(

        r"^\s*nslookup\b|"
        r"\bServer\s*:",

        block,

        re.I
    ):

        return None

    # Extract DNS Server

    server = re.search(

        r"\bServer\s*:\s*(\S+)\s+"
        r"Address\s*:\s*(\S+)",

        block,

        re.I
    )

    # Extract domain name

    name = re.search(
        r"\bName\s*:\s*(\S+)",
        block,
        re.I
    )

    command = re.match(
        r"\s*nslookup\s+(\S+)",
        block,
        re.I
    )

    failed_name = re.search(
        r"can't find\s+([^:\s]+)\s*:",
        block,
        re.I
    )

    if name:

        domain = name.group(1)

    elif failed_name:

        domain = failed_name.group(1)

    elif command:

        domain = command.group(1)

    else:

        domain = "chưa xác định"

    lines = [

        f"Kết quả DNS: {domain}"
    ]

    if server:

        server_name, server_ip = server.groups()

        lines.append(
            f"- DNS Server hiển thị: {server_ip}"
        )

        lines.append(
            f"- Tên DNS Server: {server_name}"
        )

        if server_name.lower() == "unknown":

            lines.append(
                "- Server: UnKnown có thể do "
                "không phân giải được tên "
                "máy chủ DNS. Riêng dấu hiệu "
                "này không chứng minh DNS lỗi."
            )

    # Extract result IP addresses.
    # Only read addresses after Name.

    addresses = []

    if name:

        field = re.search(

            r"\bAddresses?\s*:\s*",

            block[name.end():],

            re.I
        )

        if field:

            start = name.end() + field.end()

            for token in block[start:].split():

                ip = valid_ip(token)

                if ip is None:

                    break

                if ip not in addresses:

                    addresses.append(ip)

    # Detect DNS errors

    nx = bool(
        re.search(
            r"Non-existent domain|\bNXDOMAIN\b",
            block,
            re.I
        )
    )

    timeout = bool(
        re.search(
            r"DNS request timed out|"
            r"\brequest timed out\b",
            block,
            re.I
        )
    )

    fail = bool(
        re.search(
            r"\bSERVFAIL\b|Server failed|"
            r"Query refused|\bREFUSED\b",
            block,
            re.I
        )
    )

    lines.append("")

    # Successful DNS response

    if addresses:

        if nx or fail:

            lines.append(
                "Có cả địa chỉ trả về và "
                "thông báo lỗi. Cần tách "
                "riêng các truy vấn để xác nhận."
            )

        else:

            lines.append(
                "Phân giải tên miền thành công."
            )

        for version in (4, 6):

            group = [

                str(ip)

                for ip in addresses

                if ip.version == version
            ]

            if group:

                lines.append(
                    f"- IPv{version} ({len(group)}):"
                )

                for ip in group:

                    lines.append(f"  {ip}")

        if timeout:

            lines.append(
                "Có timeout nhưng vẫn có "
                "địa chỉ trả về. Không kết luận "
                "toàn bộ truy vấn thất bại."
            )

    # NXDOMAIN

    elif nx:

        lines.extend([

            "Trạng thái: NXDOMAIN.",

            "Tên miền không tồn tại theo "
            "phản hồi DNS.",

            "Điều này không đồng nghĩa "
            "máy tính bị mất Internet."
        ])

    # DNS timeout

    elif timeout:

        lines.extend([

            "Trạng thái: DNS Timeout.",

            "Chưa nhận được phản hồi DNS "
            "trong thời gian chờ.",

            "Có thể liên quan đến DNS Server, "
            "đường truyền hoặc chính sách mạng. "
            "Chưa đủ thông tin xác định nguyên nhân."
        ])

    # Other DNS errors

    elif fail:

        lines.append(
            "Máy chủ báo lỗi xử lý hoặc "
            "từ chối truy vấn. "
            "Cần kiểm tra thêm."
        )

    else:

        lines.append(
            "Chưa có địa chỉ kết quả hoặc "
            "thông báo lỗi đủ rõ để kết luận."
        )

    # Special DNS address

    if server and is_test_ip(server.group(2)):

        lines.extend([

            "",

            "DNS Server hiển thị thuộc dải "
            "IP dành cho tài liệu và kiểm thử.",

            "Nếu vẫn có phản hồi, không thể "
            "xác định đường đi hay máy chủ "
            "thực sự trả lời chỉ từ "
            "văn bản này."
        ])

    return "\n".join(lines)


# =====================================
# 4. INPUT CLASSIFIER
# =====================================

def analyze_network_input(text):

    text = str(text).strip()

    # Split multiple CMD outputs

    blocks = [

        p.strip()

        for p in PROMPT.split(text)

        if p.strip()
    ]

    answers = []

    kinds = set()

    for block in blocks:

        # Ping output

        if re.search(
            r"\bPinging\s+",
            block,
            re.I
        ):

            ping = parse_ping(block)

            if ping:

                answers.extend(ping)

                kinds.add("ping")

        # DNS output

        elif re.match(
            r"\s*nslookup\b|\s*Server\s*:",
            block,
            re.I
        ):

            dns = parse_dns(block)

            if dns:

                answers.append(dns)

                kinds.add("dns")

    # Return parsed results

    if answers:

        reason = (

            next(iter(kinds)) + "_parser"

            if len(kinds) == 1

            else "network_parser"
        )

        return (
            reason,
            "\n\n".join(answers)
        )

    # User only provides a command

    if len(blocks) == 1 and re.fullmatch(

        r"(?:ipconfig(?:\s+/all)?|"
        r"ping(?:\s+[\w.:%/-]+)+|"
        r"nslookup(?:\s+[\w.:%/-]+)+)",

        blocks[0],

        re.I | re.ASCII
    ):

        return (

            "command_only",

            "Bạn mới cung cấp câu lệnh, "
            "chưa có kết quả thực thi.\n\n"

            "Tôi không trực tiếp chạy lệnh "
            "trên máy tính của bạn.\n\n"

            "Hãy chạy lệnh trong CMD và gửi "
            "kết quả thực tế để tôi phân tích."
        )

    # Let the existing system handle other questions

    return None
