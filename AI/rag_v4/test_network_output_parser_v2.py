
from network_output_parser_v2 import (
    analyze_network_input
)


ping_success = """
Pinging 192.168.1.1 with 32 bytes of data:
Reply from 192.168.1.1: bytes=32 time=1ms TTL=64
Reply from 192.168.1.1: bytes=32 time=3ms TTL=64

Ping statistics for 192.168.1.1:
Packets: Sent = 4, Received = 4, Lost = 0 (0% loss),

Minimum = 1ms, Maximum = 3ms, Average = 1ms
"""


ping_timeout = """
Pinging 192.0.2.1 with 32 bytes of data:
Request timed out.
Request timed out.
Request timed out.
Request timed out.

Ping statistics for 192.0.2.1:
Packets: Sent = 4, Received = 0, Lost = 4 (100% loss),
"""


ping_unreachable = """
Pinging 192.168.1.100 with 32 bytes of data:
Reply from 192.168.1.222: Destination host unreachable.

Ping statistics for 192.168.1.100:
Packets: Sent = 4, Received = 4, Lost = 0 (0% loss),
"""


dns_success = """
Server: UnKnown
Address: 192.168.1.1

Non-authoritative answer:
Name: google.com
Addresses: 2404:6800:4003:c03::64
           142.250.198.206
"""


dns_nxdomain = """
Server: UnKnown
Address: 192.168.1.1

*** UnKnown can't find netai-test.invalid:
Non-existent domain
"""


# Synthetic DNS timeout test

dns_timeout = """
Server: UnKnown
Address: 192.0.2.1

DNS request timed out.
DNS request timed out.
"""


multiple_dns = (
    r"C:\Users\LENOVO>nslookup netai-test.invalid"
    "\n"
    + dns_nxdomain
    + r"C:\Users\LENOVO>nslookup google.com 192.0.2.1"
    + """
Server: UnKnown
Address: 192.0.2.1

Non-authoritative answer:
Name: google.com
Addresses: 2404:6800:4016:80e::200e
172.253.118.100
172.253.118.138
172.253.118.102
172.253.118.139
172.253.118.101
172.253.118.113
"""
)


def check(question, expected, fragments):

    result = analyze_network_input(question)

    if result is None:

        return False

    reason, answer = result

    return (

        reason == expected

        and all(

            fragment in answer

            for fragment in fragments
        )
    )


tests = [

    (
        "Ping success",
        check(
            ping_success,
            "ping_parser",
            ["0%", "4", "1 ms"]
        )
    ),

    (
        "Ping timeout",
        check(
            ping_timeout,
            "ping_parser",
            ["100%", "Request timed out"]
        )
    ),

    (
        "Documentation IP",
        check(
            ping_timeout,
            "ping_parser",
            ["TEST-NET", "không chứng minh"]
        )
    ),

    (
        "Destination unreachable",
        check(
            ping_unreachable,
            "ping_parser",
            ["unreachable"]
        )
    ),

    (
        "DNS success",
        check(
            dns_success,
            "dns_parser",
            ["thành công", "142.250.198.206"]
        )
    ),

    (
        "DNS IPv6",
        check(
            dns_success,
            "dns_parser",
            ["2404:6800:4003:c03::64"]
        )
    ),

    (
        "DNS Server Unknown",
        check(
            dns_success,
            "dns_parser",
            ["192.168.1.1", "UnKnown"]
        )
    ),

    (
        "DNS NXDOMAIN",
        check(
            dns_nxdomain,
            "dns_parser",
            ["NXDOMAIN", "netai-test.invalid"]
        )
    ),

    (
        "DNS Timeout",
        check(
            dns_timeout,
            "dns_parser",
            ["DNS Timeout"]
        )
    ),

    (
        "Multiple DNS results",
        check(
            multiple_dns,
            "dns_parser",
            ["NXDOMAIN", "IPv4 (6)", "IPv6 (1)"]
        )
    ),

    (
        "Flattened DNS results",
        check(
            " ".join(multiple_dns.split()),
            "dns_parser",
            ["NXDOMAIN", "IPv4 (6)", "IPv6 (1)"]
        )
    ),

    (
        "Command only",
        check(
            "nslookup google.com 192.0.2.1",
            "command_only",
            ["chưa có kết quả thực thi"]
        )
    ),

    (
        "Normal knowledge question",
        analyze_network_input(
            "ipconfig có tác dụng gì?"
        ) is None
    ),

    (
        "Preserve ipconfig V1",
        analyze_network_input(
            "Windows IP Configuration "
            "Wireless LAN adapter Wi-Fi: "
            "IPv4 Address: 192.168.1.222"
        ) is None
    )
]


passed = 0

print("=" * 60)

print("NETAI NETWORK OUTPUT PARSER V2")

print("=" * 60)

for name, ok in tests:

    passed += int(ok)

    print(
        name,
        ":",
        "PASS" if ok else "FAIL"
    )

print("\nMULTIPLE DNS ANSWER:\n")

result = analyze_network_input(multiple_dns)

if result:

    print(result[1])

print("\n" + "=" * 60)

print(
    f"TESTS PASSED: {passed}/{len(tests)}"
)

print("=" * 60)
