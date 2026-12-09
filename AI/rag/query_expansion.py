
import re
import ipaddress
import unicodedata


# =====================================
# 1. NETWORK CONFIGURATION
# =====================================

PRIVATE_NETWORKS = [
    ipaddress.IPv4Network("10.0.0.0/8"),
    ipaddress.IPv4Network("172.16.0.0/12"),
    ipaddress.IPv4Network("192.168.0.0/16")
]

APIPA_NETWORK = ipaddress.IPv4Network(
    "169.254.0.0/16"
)


# =====================================
# 2. NORMALIZE TEXT
# =====================================

def normalize(text):

    text = text.lower().replace("đ", "d")

    text = unicodedata.normalize(
        "NFD", text
    )

    text = "".join(
        char for char in text
        if unicodedata.category(char) != "Mn"
    )

    return re.sub(
        r"\s+", " ", text
    ).strip()


# =====================================
# 3. EXTRACT IPV4 ADDRESSES
# =====================================

def extract_ipv4(text):

    values = re.findall(
        r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])",
        text
    )

    addresses = []

    for value in values:

        try:

            addresses.append(
                ipaddress.IPv4Address(value)
            )

        except ValueError:

            continue

    return list(dict.fromkeys(addresses))


# =====================================
# 4. CHECK RFC1918 PRIVATE IP
# =====================================

def private_network_of(address):

    for network in PRIVATE_NETWORKS:

        if address in network:

            return network

    return None


# =====================================
# 5. QUERY EXPANSION
# =====================================

def expand_query(question):

    normalized = normalize(question)

    additions = []

    def add(text):

        if text not in additions:

            additions.append(text)

    def contains_any(phrases):

        return any(
            phrase in normalized
            for phrase in phrases
        )

    # ---------------------------------
    # 5.1 IPv4 address recognition
    # ---------------------------------

    addresses = extract_ipv4(normalized)

    for address in addresses:

        if address in APIPA_NETWORK:

            add("APIPA 169.254 DHCP IP tu cap")

        elif address.is_loopback:

            add("loopback localhost 127.0.0.1")

    # APIPA prefix recognition

    if re.search(
        r"(?<!\d)169\.254(?!\d)",
        normalized
    ):

        add("APIPA 169.254 DHCP IP tu cap")

    # Private IPv4 classification

    private_intent = contains_any([

        "ip rieng",
        "ipv4 rieng",
        "dia chi rieng",
        "mang rieng",
        "private ip",
        "private ipv4",
        "rfc1918",
        "rfc 1918",
        "ip cong cong",
        "public ip"
    ])

    if private_intent:

        add(
            "private ip public ip ip rieng "
            "ip cong cong rfc1918"
        )

        for address in addresses:

            network = private_network_of(address)

            if network is not None:

                add(str(network))

    # IPv6 link-local recognition

    if contains_any([
        "fe80",
        "ipv6 link-local",
        "ipv6 link local"
    ]):

        add(
            "IPv6 fe80 link local "
            "dia chi IPv6 lien ket cuc bo"
        )

    # ---------------------------------
    # 5.2 Network terminology rules
    # ---------------------------------

    rules = [

        (
            ["flushdns", "xoa cache dns", "xoa dns cache"],
            "ipconfig /flushdns DNS cache"
        ),

        (
            ["dhcp client", "dich vu dhcp"],
            "DHCP Client Get-Service Dhcp"
        ),

        (
            [
                "thoi gian thue",
                "thoi diem het han thue",
                "lease expires",
                "lease obtained",
                "het han thue"
            ],
            "DHCP lease thoi gian thue dia chi IP ipconfig /all"
        ),

        (
            [
                "trung ip",
                "xung dot ip",
                "cung dia chi ip",
                "cung dia chi ipv4",
                "duplicate ip",
                "ip conflict"
            ],
            "IP conflict trung IP xung dot IP duplicate IP"
        ),

        (
            ["dns request timed out", "dns timeout"],
            "DNS nslookup DNS Server"
        ),

        (
            ["nxdomain", "non-existent domain", "nonexistent domain"],
            "NXDOMAIN ten mien khong ton tai DNS nslookup"
        ),

        (
            ["servfail", "server failed"],
            "DNS SERVFAIL server failure"
        ),

        (
            ["server unknown", "dns server unknown"],
            "nslookup Server Unknown PTR reverse DNS"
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
        ),

        (
            ["cuong do tin hieu", "tin hieu wifi", "tin hieu khong day"],
            "Wi-Fi signal netsh wlan show interfaces"
        ),

        (
            ["spanning tree", "spanning-tree", "stp"],
            "STP spanning tree loop broadcast storm"
        ),

        (
            ["firewall", "tuong lua"],
            "Windows Firewall kiem tra an toan"
        )
    ]

    for phrases, extra in rules:

        if contains_any(phrases):

            add(extra)

    # ---------------------------------
    # 5.3 Multiple devices offline
    # ---------------------------------

    multiple_devices = contains_any([

        "nhieu thiet bi",
        "tat ca thiet bi",
        "ca hai thiet bi",
        "dien thoai cung mang",
        "dien thoai cung khong",
        "may khac cung",
        "toan bo thiet bi"
    ])

    internet_problem = contains_any([

        "mat mang",
        "mat internet",
        "khong co internet",
        "khong truy cap internet",
        "khong truy cap duoc internet",
        "khong vao mang"
    ])

    if multiple_devices and internet_problem:

        add(
            "WAN ISP Router modem "
            "mat internet nhieu thiet bi "
            "duong truyen internet"
        )

    # ---------------------------------
    # 5.4 Ping works but HTTPS fails
    # ---------------------------------

    if contains_any(["ping"]) and contains_any([

        "https",
        "khong mo duoc website",
        "khong vao web",
        "cong 443"
    ]):

        add(
            "ping duoc nhung khong vao web "
            "HTTPS TCP Test-NetConnection cong 443"
        )

    # ---------------------------------
    # 5.5 NetAI capability
    # ---------------------------------

    if "netai" in normalized and contains_any([

        "tu xac nhan",
        "tu kiem tra",
        "tu sua",
        "kiem tra truc tiep",
        "tu dong"
    ]):

        add(
            "NetAI gioi han tro ly ao "
            "kiem tra tu dong chan doan mang"
        )

    # ---------------------------------
    # 5.6 Return expanded query
    # ---------------------------------

    if not additions:

        return question

    return question + " " + " ".join(additions)


# =====================================
# 6. TEST QUERY EXPANSION
# =====================================

if __name__ == "__main__":

    questions = [

        "Máy tính nhận IP 169.254.10.20",

        "172.20.5.10 có phải địa chỉ IPv4 riêng không?",

        "Làm sao xem thời điểm hết hạn thuê địa chỉ IP?",

        "Hai máy tính sử dụng cùng địa chỉ IPv4",

        "Điện thoại cùng mạng cũng không truy cập Internet",

        "Ping được nhưng HTTPS không hoạt động",

        "NXDOMAIN có giống lỗi timeout không?",

        "NetAI có thể tự xác nhận kết nối Internet không?"
    ]

    for index, question in enumerate(questions, 1):

        print("\n" + "=" * 60)

        print("Test:", index)

        print("Original:", question)

        print("Expanded:", expand_query(question))
