"""Conservative routing for explicit network calculations; no live probing."""
import re
import ipaddress
import unicodedata
from network_tools import NetworkTools as NT

IP = r'(?<![\w.])(?:\d{1,3}\.){3}\d{1,3}(?![\w.])'
CIDR = IP + r'\s*/\s*\d{1,3}(?!\d)'


def route(question):
    q = unicodedata.normalize('NFC', question).casefold()
    q = ''.join(c for c in unicodedata.normalize('NFD', q) if unicodedata.category(c) != 'Mn').replace('đ','d')
    if '\n' in q or len(q) > 600:
        return None
    # Do not interpret troubleshooting evidence or commands as math exercises.
    if re.search(r'\b(?:ping|tracert|ipconfig|nslookup|dhcp|firewall|mat mang|khong vao|khong ket noi|loi gi)\b', q):
        return None
    cidrs = [re.sub(r'\s+', '', x) for x in re.findall(CIDR, q)]
    ips = re.findall(IP, q)
    prefixes = re.findall(r'/\s*(\d{1,3})(?!\d)', q)
    try:
        if re.search(r'\b(?:rut gon|mo rong|viet day du|compress|expand)\b', q):
            candidates = [x.strip('.,;!?()[]') for x in re.findall(r'[0-9a-f:]{2,}',q) if ':' in x]
            if len(candidates) != 1 or '/' in q:
                return None
            d = NT.ipv6_format(candidates[0])
            return 'ipv6_format', f"Dạng rút gọn: {d['compressed']}\nDạng đầy đủ: {d['expanded']}\nQuy tắc: bỏ số 0 ở đầu mỗi nhóm và dùng :: tối đa một lần để thay dãy nhóm 0 liên tiếp."
        if re.search(r'\b(?:chia|split)\b',q) and len(cidrs)==1:
            m = re.search(r'(\d+)\s*(?:mang con|subnet|mang)\b',q)
            if not m: return None
            count = int(m.group(1))
            if count > 64:
                return 'clarification', 'Công cụ hiện liệt kê tối đa 64 mạng con mỗi yêu cầu. Hãy yêu cầu số lượng nhỏ hơn.'
            data = NT.split_subnet(cidrs[0],count)
            prefix = data[0]['prefix']; old = int(cidrs[0].split('/')[1])
            lines = [f'Chia {cidrs[0]} thành {count} mạng con bằng nhau: mượn {prefix-old} bit, prefix mới /{prefix}.']
            lines += [f"{i}. {d['network']}/{prefix} — địa chỉ cuối: {d['broadcast']}" for i,d in enumerate(data,1)]
            lines.append(f"Mỗi mạng có {data[0]['total_addresses']} địa chỉ; {data[0]['usable_hosts']} địa chỉ host theo quy ước IPv4.")
            if prefix >= 31: lines.append('/31 áp dụng cho liên kết điểm-điểm; /32 chỉ một địa chỉ. Không có broadcast dành riêng như subnet thông thường.')
            return 'split_subnet','\n'.join(lines)
        if re.search(r'\b(?:cung|same)\s+(?:mot\s+)?(?:subnet|mang)\b',q) and len(ips)==2 and prefixes and len(set(prefixes))==1:
            p=int(prefixes[0]); same=NT.same_subnet(*ips,p)
            nets=[NT.calculate_subnet(f'{ip}/{p}')["network"] for ip in ips]
            return 'same_subnet',f'{ips[0]} thuộc {nets[0]}/{p}; {ips[1]} thuộc {nets[1]}/{p}. Hai IP '+('cùng mạng con.' if same else 'khác mạng con.')
        if len(cidrs)==1 and len(ips)==1 and re.search(r'\b(?:tinh|network|broadcast|host|subnet mask|dia chi mang|dai ip)\b',q):
            d=NT.calculate_subnet(cidrs[0]); p=d['prefix']
            lines=[f"Network: {d['network']}/{p}",f"Subnet mask: {d['subnet_mask']}",f"Broadcast: {d['broadcast']}" if p<31 else 'Không có broadcast dành riêng trong trường hợp này.',f"Dải host: {d['first_host']} – {d['last_host']}",f"Số địa chỉ: 2^{32-p} = {d['total_addresses']}",f"Số host khả dụng: {d['usable_hosts']}"]
            lines.append(f"Cách tính: lấy IP AND subnet mask để tìm Network; số host = 2^{32-p} - 2." if p<31 else ('/31: hai địa chỉ dùng cho liên kết điểm-điểm.' if p==31 else '/32: một địa chỉ duy nhất.'))
            return 'calculate_subnet','\n'.join(lines)
        if not ips and len(prefixes)==1 and re.search(r'\b(?:mask|mat na mang)\b',q):
            p=int(prefixes[0]); mask=NT.prefix_to_mask(p)
            return 'prefix_to_mask', f'/{p} tương ứng subnet mask {mask}. Có {p} bit mạng và {32-p} bit host.'
    except ValueError:
        return 'clarification','Dữ liệu địa chỉ, prefix hoặc số mạng con chưa hợp lệ. Hãy kiểm tra IPv4/IPv6, CIDR và số mạng con (lũy thừa của 2).'
    return None
