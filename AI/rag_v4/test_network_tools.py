from network_tools import NetworkTools as NT

result = NT.calculate_subnet("192.168.1.130/26")

assert result["network"] == "192.168.1.128"
assert result["broadcast"] == "192.168.1.191"
assert result["first_host"] == "192.168.1.129"
assert result["last_host"] == "192.168.1.190"
assert result["usable_hosts"] == 62

print("[PASS] IPv4 subnet calculation")

assert NT.prefix_to_mask(28) == "255.255.255.240"
assert NT.prefix_to_mask(24) == "255.255.255.0"

print("[PASS] Prefix to subnet mask")

assert NT.same_subnet(
    "192.168.1.130", "192.168.1.150", 26
)

assert not NT.same_subnet(
    "192.168.1.130", "192.168.1.200", 26
)

print("[PASS] Same subnet detection")

subnets = NT.split_subnet("10.20.0.0/16", 4)

assert len(subnets) == 4
assert subnets[0]["prefix"] == 18
assert subnets[-1]["network"] == "10.20.192.0"
assert subnets[0]["usable_hosts"] == 16382

print("[PASS] Split IPv4 subnet")

subnets = NT.split_subnet("172.24.8.0/22", 8)

assert len(subnets) == 8
assert subnets[0]["prefix"] == 25
assert subnets[-1]["network"] == "172.24.11.128"
assert subnets[0]["usable_hosts"] == 126

print("[PASS] Advanced subnet splitting")

ipv6 = NT.ipv6_format(
    "2001:0db8:0000:0000:0000:0000:0000:000a"
)

assert ipv6["compressed"] == "2001:db8::a"

print("[PASS] IPv6 compression")

assert NT.classify_ipv4(
    "169.254.10.20"
)["is_apipa"]

assert NT.classify_ipv4(
    "192.168.1.1"
)["is_private_rfc1918"]

assert NT.classify_ipv4(
    "127.0.0.1"
)["is_loopback"]

assert NT.classify_ipv4(
    "8.8.8.8"
)["is_global"]

print("[PASS] IPv4 classification")

assert NT.calculate_subnet(
    "192.168.1.0/31"
)["usable_hosts"] == 2

assert NT.calculate_subnet(
    "192.168.1.1/32"
)["usable_hosts"] == 1

print("[PASS] Edge cases /31 and /32")

print("=" * 50)
print("ALL 8 NETWORK TOOLS TEST GROUPS PASSED")
