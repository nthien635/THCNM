import ipaddress


class NetworkTools:

    @staticmethod
    def calculate_subnet(cidr):
        network = ipaddress.IPv4Network(
            cidr, strict=False
        )

        total = network.num_addresses

        if network.prefixlen >= 31:
            first = network.network_address
            last = network.broadcast_address
            usable = total
        else:
            first = network.network_address + 1
            last = network.broadcast_address - 1
            usable = total - 2

        return {
            "network": str(network.network_address),
            "prefix": network.prefixlen,
            "subnet_mask": str(network.netmask),
            "wildcard_mask": str(network.hostmask),
            "broadcast": str(network.broadcast_address),
            "first_host": str(first),
            "last_host": str(last),
            "total_addresses": total,
            "usable_hosts": usable
        }

    @staticmethod
    def prefix_to_mask(prefix):
        prefix = int(str(prefix).strip("/"))
        network = ipaddress.IPv4Network(
            f"0.0.0.0/{prefix}"
        )
        return str(network.netmask)

    @staticmethod
    def same_subnet(ip1, ip2, prefix):
        prefix = int(str(prefix).strip("/"))

        network1 = ipaddress.IPv4Network(
            f"{ip1}/{prefix}", strict=False
        )

        network2 = ipaddress.IPv4Network(
            f"{ip2}/{prefix}", strict=False
        )

        return network1 == network2

    @staticmethod
    def split_subnet(cidr, count):
        network = ipaddress.IPv4Network(
            cidr, strict=True
        )

        count = int(count)

        if count < 1 or count & (count - 1):
            raise ValueError(
                "Subnet count must be a power of two"
            )

        if count > 4096:
            raise ValueError("Too many subnets")

        extra_bits = count.bit_length() - 1
        new_prefix = network.prefixlen + extra_bits

        if new_prefix > 32:
            raise ValueError("Invalid subnet count")

        if count == 1:
            return [
                NetworkTools.calculate_subnet(str(network))
            ]

        return [
            NetworkTools.calculate_subnet(str(subnet))
            for subnet in network.subnets(
                new_prefix=new_prefix
            )
        ]

    @staticmethod
    def ipv6_format(address):
        ip = ipaddress.IPv6Address(address)

        return {
            "compressed": ip.compressed,
            "expanded": ip.exploded
        }

    @staticmethod
    def classify_ipv4(address):
        ip = ipaddress.IPv4Address(address)

        return {
            "address": str(ip),
            "is_apipa": ip in ipaddress.IPv4Network(
                "169.254.0.0/16"
            ),
            "is_private_rfc1918": any(
                ip in ipaddress.IPv4Network(block)
                for block in [
                    "10.0.0.0/8",
                    "172.16.0.0/12",
                    "192.168.0.0/16"
                ]
            ),
            "is_loopback": ip.is_loopback,
            "is_multicast": ip.is_multicast,
            "is_global": ip.is_global
        }
