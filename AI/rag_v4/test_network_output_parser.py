
from network_output_parser import (
    parse_ipconfig,
    answer_ipconfig
)


sample = """
Windows IP Configuration

Ethernet adapter vEthernet (Default Switch):

    IPv4 Address. . . . : 172.18.128.1
    Subnet Mask . . . . : 255.255.240.0
    Default Gateway . . :

Wireless LAN adapter Local Area Connection* 1:

    Media State . . . . : Media disconnected

Ethernet adapter VMware Network Adapter VMnet1:

    IPv4 Address. . . . : 192.168.128.1
    Subnet Mask . . . . : 255.255.255.0

Ethernet adapter VMware Network Adapter VMnet8:

    IPv4 Address. . . . : 192.168.10.1
    Subnet Mask . . . . : 255.255.255.0

Wireless LAN adapter Wi-Fi:

    IPv4 Address. . . . : 192.168.1.222
    Subnet Mask . . . . : 255.255.255.0
    Default Gateway . . : fe80::1%23
                           192.168.1.1

Ethernet adapter Ethernet:

    Media State . . . . : Media disconnected
"""


adapters = parse_ipconfig(sample)

wifi = next(

    a for a in adapters

    if a["name"] == "Wi-Fi"
)

answer = answer_ipconfig(sample)

flat_sample = " ".join(sample.split())

apipa_sample = """
Windows IP Configuration

Wireless LAN adapter Wi-Fi:

    Autoconfiguration IPv4 Address. . : 169.254.10.20
    Subnet Mask . . . . : 255.255.0.0
"""


tests = [

    (
        "Detect all adapters",
        len(adapters) == 6
    ),

    (
        "Detect Wi-Fi IPv4",
        wifi["ipv4"] == "192.168.1.222"
    ),

    (
        "Detect subnet mask",
        wifi["mask"] == "255.255.255.0"
    ),

    (
        "Detect IPv4 gateway",
        wifi["gateway"] == "192.168.1.1"
    ),

    (
        "Detect IPv6 gateway",
        wifi["gateway6"] == "fe80::1"
    ),

    (
        "Detect virtual adapters",
        sum(a["virtual"] for a in adapters) == 4
    ),

    (
        "Detect disconnected Ethernet",
        any(
            a["name"] == "Ethernet"
            and a["disconnected"]
            for a in adapters
        )
    ),

    (
        "Calculate subnet",
        "192.168.1.0/24" in answer
    ),

    (
        "Parse flattened output",
        "ping 192.168.1.1"
        in answer_ipconfig(flat_sample)
    ),

    (
        "Detect APIPA",
        "APIPA" in answer_ipconfig(apipa_sample)
    ),

    (
        "Ignore normal knowledge question",
        answer_ipconfig("ipconfig la gi?") is None
    )
]


passed = 0

print("=" * 60)

print("NETAI NETWORK OUTPUT PARSER V1")

print("=" * 60)

for name, ok in tests:

    passed += int(ok)

    print(
        name,
        ":",
        "PASS" if ok else "FAIL"
    )

print("\nPARSED ADAPTERS:")

for adapter in adapters:

    print(adapter)

print("\nFINAL ANSWER:")

print(answer)

print("\n" + "=" * 60)

print(f"TESTS PASSED: {passed}/{len(tests)}")

print("=" * 60)
