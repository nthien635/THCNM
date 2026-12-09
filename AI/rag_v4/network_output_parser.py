
import re
import ipaddress


# =====================================
# 1. NETWORK ADAPTER PATTERN
# =====================================

HEADER = re.compile(
    r"\b(Wireless LAN|Ethernet|Tunnel|PPP|Unknown)"
    r"\s+adapter\s+([^:\r\n]+):",
    re.I
)


# =====================================
# 2. EXTRACT IPV4 FIELD
# =====================================

def field_ip(block, label):

    match = re.search(
        rf"\b{label}[.\s]*:\s*"
        r"((?:\d{1,3}\.){3}\d{1,3})"
        r"(?!\d|\.\d)",
        block,
        re.I
    )

    if match:

        try:

            return str(
                ipaddress.IPv4Address(
                    match.group(1)
                )
            )

        except ValueError:

            pass

    return None


# =====================================
# 3. EXTRACT DEFAULT GATEWAY
# =====================================

def gateways(block):

    match = re.search(
        r"\bDefault Gateway[.\s]*:\s*",
        block,
        re.I
    )

    v4 = None
    v6 = None

    if match:

        for token in block[match.end():].split():

            try:

                address = ipaddress.ip_address(
                    token.split("%", 1)[0]
                )

            except ValueError:

                break

            if address.version == 4:

                v4 = str(address)

            else:

                v6 = str(address)

    return v4, v6


# =====================================
# 4. PARSE IPCONFIG OUTPUT
# =====================================

def parse_ipconfig(text):

    if "windows ip configuration" not in text.lower():

        return []

    headers = list(
        HEADER.finditer(text)
    )

    adapters = []

    for i, header in enumerate(headers):

        end = (
            headers[i + 1].start()
            if i + 1 < len(headers)
            else len(text)
        )

        block = text[header.end():end]

        kind, name = header.groups()

        label = name.strip().lower()

        # Recognize common virtual adapters

        virtual = (

            kind.lower() not in (
                "wireless lan",
                "ethernet"
            )

            or any(

                x in label

                for x in (

                    "vmware",
                    "vmnet",
                    "vethernet",
                    "virtual",
                    "virtualbox",
                    "hyper-v",
                    "loopback",
                    "wi-fi direct"
                )
            )

            or bool(

                re.search(
                    r"local area connection\s*\*",
                    label
                )
            )
        )

        gw4, gw6 = gateways(block)

        adapters.append({

            "name": name.strip(),

            "type": kind,

            "virtual": virtual,

            "disconnected": bool(

                re.search(

                    r"\bMedia State[.\s]*:"
                    r"\s*Media disconnected",

                    block,

                    re.I
                )
            ),

            "ipv4": field_ip(
                block,
                r"(?:Autoconfiguration\s+)?IPv4 Address"
            ),

            "mask": field_ip(
                block,
                r"Subnet Mask"
            ),

            "gateway": gw4,

            "gateway6": gw6
        })

    return adapters


# =====================================
# 5. GENERATE DIAGNOSTIC ANSWER
# =====================================

def answer_ipconfig(text):

    adapters = parse_ipconfig(text)

    if not adapters:

        return None

    # Ignore recognized virtual adapters

    physical = [

        a for a in adapters

        if not a["virtual"]
    ]

    # Ignore disconnected adapters

    connected = [

        a for a in physical

        if not a["disconnected"]
    ]

    # Avoid guessing if multiple adapters exist

    if len(connected) != 1:

        names = ", ".join(

            a["name"] for a in physical

        ) or "chưa xác định"

        return (

            f"Các card mạng không thuộc nhóm "
            f"ảo đã nhận diện: {names}.\n\n"

            "Bạn đang sử dụng card mạng nào "
            "để truy cập Internet?"
        )

    adapter = connected[0]

    ip = adapter["ipv4"]

    mask = adapter["mask"]

    gateway = adapter["gateway"]

    lines = [

        f"Dựa trên kết quả ipconfig bạn gửi, "
        f"card mạng cần ưu tiên là "
        f"{adapter['name']}.",

        "",

        f"- IPv4: {ip or 'Chưa xác định'}",

        f"- Subnet Mask: {mask or 'Chưa xác định'}",

        f"- Default Gateway IPv4: "
        f"{gateway or 'Chưa xác định'}"
    ]

    if any(x["virtual"] for x in adapters):

        lines.append(

            "- Có card mạng ảo; không nên "
            "mặc định chúng là nguyên nhân "
            "mất Internet."
        )

    if any(x["disconnected"] for x in physical):

        lines.append(

            "- Card mạng khác báo Media "
            "disconnected không nhất thiết "
            "là lỗi nếu không sử dụng."
        )

    # =====================================
    # 6. CHECK APIPA
    # =====================================

    if (

        ip

        and ipaddress.IPv4Address(ip)

        in ipaddress.IPv4Network(
            "169.254.0.0/16"
        )
    ):

        lines.extend([

            "",

            "IPv4 thuộc dải link-local APIPA. "
            "Nếu đang dùng DHCP, có thể máy "
            "chưa nhận được cấu hình từ "
            "DHCP Server.",

            "Hãy kiểm tra kết nối Wi-Fi hoặc "
            "dây mạng và trạng thái DHCP "
            "bằng ipconfig /all."
        ])

    # =====================================
    # 7. CHECK SUBNET AND GATEWAY
    # =====================================

    elif ip and mask and gateway:

        try:

            network = ipaddress.IPv4Network(

                f"{ip}/{mask}",

                strict=False
            )

            same = (

                ipaddress.IPv4Address(gateway)

                in network
            )

        except ValueError:

            same = None

        if same is True:

            lines.extend([

                "",

                f"IPv4 và Gateway cùng mạng "
                f"con {network}.",

                "Chưa thể kết luận Internet "
                "hoặc DNS hoạt động chỉ từ "
                "ipconfig.",

                "",

                "Hãy chạy:",

                f"ping {gateway}",

                "ping 8.8.8.8",

                "",

                "Gửi kết quả hai lệnh để "
                "khoanh vùng sự cố."
            ])

        else:

            lines.extend([

                "",

                "Chưa xác nhận được IPv4 "
                "và Gateway thuộc cùng mạng con.",

                "Hãy kiểm tra lại Subnet Mask, "
                "Gateway và kết quả ipconfig /all. "
                "Chưa cần thay đổi cấu hình."
            ])

    # =====================================
    # 8. INSUFFICIENT INFORMATION
    # =====================================

    else:

        lines.extend([

            "",

            "Chưa đủ thông tin để xác nhận "
            "kết nối IPv4. Máy vẫn có thể dùng IPv6.",

            "Hãy cung cấp kết quả ipconfig /all "
            "của card mạng đang dùng."
        ])

    return "\n".join(lines)
