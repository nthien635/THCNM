
import re
import ipaddress
import unicodedata


def normalize(text):

    text = text.lower().replace("đ", "d")

    text = unicodedata.normalize(
        "NFD", text
    )

    return "".join(
        char for char in text
        if unicodedata.category(char) != "Mn"
    )


def expand_query(question):

    normalized = normalize(question)

    additions = []

    # 1. Detect IPv4 addresses

    ipv4_addresses = re.findall(
        r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])",
        normalized
    )

    for value in ipv4_addresses:

        try:

            address = ipaddress.IPv4Address(value)

            if address in ipaddress.IPv4Network(
                "169.254.0.0/16"
            ):

                additions.append(
                    "APIPA 169.254 DHCP IP tu cap"
                )

            elif address.is_loopback:

                additions.append(
                    "loopback localhost"
                )

        except ValueError:

            continue

    # 2. Detect APIPA prefix

    if re.search(
        r"(?<!\d)169\.254(?!\d)",
        normalized
    ):

        additions.append(
            "APIPA DHCP IP tu cap"
        )

    # 3. Network terminology

    rules = [

        (
            ["flushdns", "xoa cache dns"],
            "ipconfig /flushdns DNS cache"
        ),

        (
            ["dhcp client", "dich vu dhcp"],
            "DHCP Client Get-Service Dhcp"
        ),

        (
            ["dns request timed out", "dns timeout"],
            "DNS nslookup DNS Server"
        ),

        (
            ["router-on-a-stick", "router on a stick"],
            "Router-on-a-Stick inter-vlan routing"
        ),

        (
            ["tracert dau sao", "tracert xuat hien dau sao"],
            "tracert hop TTL dau sao"
        ),

        (
            ["media disconnected"],
            "Ethernet cap mang card mang"
        ),

        (
            ["err_proxy_connection_failed"],
            "Proxy WinHTTP loi trinh duyet"
        ),

        (
            ["destination host unreachable"],
            "ping routing gateway"
        ),

        (
            ["native vlan mismatch"],
            "Native VLAN Trunk"
        ),

        (
            ["get-netadapter"],
            "card mang Windows network adapter"
        )
    ]

    for phrases, extra in rules:

        if any(
            phrase in normalized
            for phrase in phrases
        ):

            additions.append(extra)

    # 4. Remove duplicate additions

    additions = list(
        dict.fromkeys(additions)
    )

    if not additions:

        return question

    return (
        question
        + " "
        + " ".join(additions)
    )


if __name__ == "__main__":

    questions = [

        "May tinh nhan IP 169.254.10.20",

        "Lenh ipconfig /flushdns co tac dung gi?",

        "Lam sao kiem tra dich vu DHCP Client?",

        "Router-on-a-Stick la gi?",

        "Tracert xuat hien dau sao"
    ]

    for question in questions:

        print("\nOriginal:", question)

        print(
            "Expanded:",
            expand_query(question)
        )
