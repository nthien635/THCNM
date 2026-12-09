"""Evidence-based Windows network diagnosis. No execution or network access."""
import ipaddress
import re
import unicodedata

from network_output_parser import parse_ipconfig
from network_output_parser_v2 import PROMPT, valid_ip, is_test_ip

VERSION = '1.1'
PING_HEADER = re.compile(r'\bPinging\s+(.+?)\s+with\s+\d+\s+bytes\s+of\s+data\s*:', re.I)
PACKETS = re.compile(r'Packets\s*:\s*Sent\s*=\s*(\d+)\s*,\s*Received\s*=\s*(\d+)\s*,\s*Lost\s*=\s*(\d+)\s*\(\s*(\d+)%\s*loss\s*\)', re.I)


def normalized(text):
    text = unicodedata.normalize('NFD', text.lower().replace('đ', 'd'))
    return ' '.join(''.join(c for c in text if not unicodedata.combining(c)).split())


def is_summary(text):
    q = normalized(text)
    return any(x in q for x in ('tong hop', 'ket luan chan doan', 'tom tat ket qua kiem tra')) and any(x in q for x in ('ket qua', 'chan doan', 'su co', 'cau hinh', 'nguyen nhan'))


def is_new_issue(text):
    q = normalized(text)
    if '?' in text or is_summary(text) or len(q) > 300:
        return False
    if any(x in q for x in ('windows ip configuration', 'pinging ', 'server:', 'nslookup', 'ping ', 'ipconfig', 'van ', 'chua ', 'sau khi', 'neu ', 'gia su', 'vi du', 'tai sao', 'vi sao', 'lam the nao', 'da khac phuc', 'da sua', 'da het loi', 'thanh cong')):
        return False
    return any(x in q for x in ('khong truy cap duoc', 'khong truy cap internet', 'khong co internet', 'khong mo duoc website', 'khong vao duoc mang', 'khong vao mang', 'mat internet', 'mat mang', 'khong ket noi duoc wi-fi', 'khong ket noi duoc wifi')) and any(x in q for x in ('wifi', 'wi-fi', 'ethernet', 'internet', 'website', 'mang'))


def scope_history(history, question, is_resolved=None):
    """Do not let a new standalone problem inherit old test output."""
    if is_new_issue(question):
        return []
    start = 0
    for i, item in enumerate(history):
        if item.get('role') != 'user':
            continue
        message = item.get('content', '')
        if is_new_issue(message) or (is_resolved and '?' not in message and is_resolved(message)):
            start = i
    return list(history[start:])


def ping_records(block):
    headers = list(PING_HEADER.finditer(block))
    for i, h in enumerate(headers):
        end = headers[i+1].start() if i+1 < len(headers) else len(block)
        body = block[h.end():end]
        target = h.group(1).strip()
        bracket = re.search(r'\[([^]]+)\]', target)
        ip = valid_ip(bracket.group(1) if bracket else target)
        if ip is None or is_test_ip(str(ip)):
            continue
        # Match actual replies, not ICMP unreachable messages or a later reply.
        echoes = []
        for reply in re.finditer(r'Reply from\s+(\S+?)\s*:\s*(?=bytes=|time[=<]|TTL=)', body, re.I):
            source = valid_ip(reply.group(1))
            if source == ip:
                echoes.append(reply)
        stat = PACKETS.search(body)
        loss = None
        if stat:
            sent, received, lost, percent = map(int, stat.groups())
            if sent > 0 and received + lost == sent and 0 <= percent <= 100:
                loss = percent
        error = bool(re.search(r'Request timed out|Destination (?:host|net|network) unreachable', body, re.I))
        if echoes:
            status = 'partial' if error or (loss is not None and loss > 0) else 'success'
        elif error or (stat and loss == 100):
            status = 'failed'
        else:
            status = 'unknown'
        yield str(ip), {'status': status, 'loss': loss}


def dns_record(block):
    if not re.match(r'\s*(?:nslookup\b|Server\s*:)', block, re.I):
        return None
    server = re.search(r'\bServer\s*:\s*\S+\s+Address\s*:\s*(\S+)', block, re.I)
    ip = valid_ip(server.group(1)) if server else None
    if not ip or is_test_ip(str(ip)):
        return None
    command = re.match(r'\s*nslookup\s+(\S+)(?:\s+([^\s]+))?', block, re.I)
    name = re.search(r'\bName\s*:\s*(\S+)', block, re.I)
    failed = re.search(r"can't find\s+([^:\s]+)\s*:", block, re.I)
    domain = (command.group(1) if command else name.group(1) if name else failed.group(1) if failed else '').lower().rstrip('.')
    if domain == 'invalid' or domain.endswith('.invalid'):
        return None
    # Do not mistake the resolver's Address field for an answer.
    addresses = []
    if name:
        field = re.search(r'\bAddresses?\s*:\s*', block[name.end():], re.I)
        if field:
            for token in block[name.end()+field.end():].split():
                address = valid_ip(token)
                if address is None:
                    break
                addresses.append(str(address))
    nx = bool(re.search(r'Non-existent domain|\bNXDOMAIN\b', block, re.I))
    timeout = bool(re.search(r'DNS request timed out|Request to .*?timed-out', block, re.I))
    other = bool(re.search(r'Server failed|\bSERVFAIL\b|Query refused|\bREFUSED\b', block, re.I))
    if addresses:
        status = 'mixed' if nx or other else 'success'
    elif nx:
        status = 'nxdomain'
    elif timeout:
        status = 'timeout'
    elif other:
        status = 'error'
    else:
        return None
    return {'server': str(ip), 'domain': domain or None, 'status': status}


def collect(history, question, is_resolved):
    state = {'adapter': None, 'ipv4': None, 'mask': None, 'gateway': None,
             'same_subnet': None, 'apipa': False, 'pings': {}, 'dns': {}, 'resolved': False}
    def reset():
        state.update(adapter=None, ipv4=None, mask=None, gateway=None, same_subnet=None,
                     apipa=False, pings={}, dns={}, resolved=False)
    for message in [x.get('content', '') for x in scope_history(history, question, is_resolved) if x.get('role') == 'user'] + [question]:
        if is_new_issue(message):
            reset()
            continue
        if '?' not in message and is_resolved(message):
            reset()
            state['resolved'] = True
            continue
        adapters = parse_ipconfig(message)
        if adapters:
            active = [a for a in adapters if not a['virtual'] and not a['disconnected']]
            old = (state['adapter'], state['ipv4'], state['mask'], state['gateway'])
            a = active[0] if len(active) == 1 else {}
            new = (a.get('name'), a.get('ipv4'), a.get('mask'), a.get('gateway'))
            if old != new:
                reset()
            state.update(zip(('adapter', 'ipv4', 'mask', 'gateway'), new))
            try:
                state['apipa'] = ipaddress.IPv4Address(state['ipv4']) in ipaddress.IPv4Network('169.254.0.0/16')
                net = ipaddress.IPv4Network(f"{state['ipv4']}/{state['mask']}", strict=False)
                state['same_subnet'] = ipaddress.IPv4Address(state['gateway']) in net
            except (ValueError, TypeError):
                pass
        for block in PROMPT.split(message):
            block = block.strip()
            for target, result in ping_records(block):
                state['pings'][target] = result
            dns = dns_record(block)
            if dns:
                state['dns'][(dns['server'] + '|' + (dns['domain'] or '?'))] = dns
    return state


def summarize(state):
    if state['resolved']:
        return 'Bạn đã báo sự cố được khắc phục. Không cần tiếp tục thay đổi cấu hình nếu kết nối ổn định.'
    lines = ['Tổng hợp chẩn đoán từ kết quả bạn cung cấp:']
    for label, key in [('Card mạng', 'adapter'), ('IPv4', 'ipv4'), ('Subnet Mask', 'mask'), ('Gateway', 'gateway')]:
        lines.append(f"- {label}: {state[key] or 'Chưa xác định'}")
    gateway = state['gateway']
    gw = state['pings'].get(gateway, {})
    ext = state['pings'].get('8.8.8.8', {})
    labels = {'success': 'Có phản hồi Echo', 'partial': 'Có phản hồi nhưng có dấu hiệu mất gói/lỗi', 'failed': 'Không xác nhận được phản hồi Echo', 'unknown': 'Chưa đủ dữ liệu'}
    for name, result in [('Ping Gateway', gw), ('Ping 8.8.8.8', ext)]:
        info = labels.get(result.get('status'), 'Chưa kiểm tra trong ngữ cảnh hiện có')
        if result.get('loss') is not None:
            info += f"; tỷ lệ mất theo thống kê: {result['loss']}%"
        lines.append(f'- {name}: {info}')
    # Prefer the gateway resolver if present; do not claim it is the configured DNS.
    dns = list(state['dns'].values())
    dns_labels = {'success': 'thành công', 'timeout': 'timeout', 'nxdomain': 'NXDOMAIN', 'error': 'máy chủ báo lỗi', 'mixed': 'kết quả hỗn hợp'}
    for item in dns:
        lines.append(f"- DNS {item['server']} / {item['domain'] or 'tên miền chưa rõ'}: {dns_labels[item['status']]}")
    if not dns:
        lines.append('- DNS: Chưa có kết quả phù hợp trong ngữ cảnh hiện có.')
    if state['same_subnet'] is True:
        lines.append('- IPv4 và Gateway cùng mạng con.')
    lines.append('')
    if state['apipa']:
        lines.extend(['Ưu tiên kiểm tra cấp phát IPv4 (DHCP nếu đang sử dụng). Chưa xác định nguyên nhân gốc.', 'Kiểm tra bằng ipconfig /all.'])
    elif state['same_subnet'] is False:
        lines.append('IPv4 và Gateway không cùng mạng con theo mask đã cung cấp. Kiểm tra cấu hình với quản trị mạng trước khi thay đổi.')
    elif gw.get('status') == 'failed':
        lines.append('Ưu tiên kiểm tra kết nối nội bộ tới Gateway; ICMP có thể bị chặn. Kiểm tra trạng thái Wi-Fi/dây mạng và thiết bị khác.')
    elif gw.get('status') == 'partial' or ext.get('status') == 'partial':
        lines.append('Có dấu hiệu kết nối không ổn định; cần kiểm tra chất lượng kết nối và đối chiếu thêm với thiết bị khác.')
    elif gw.get('status') == 'success' and ext.get('status') == 'failed':
        lines.append('Có phản hồi từ Gateway nhưng chưa xác nhận được kết nối IP bên ngoài. Kiểm tra kết nối WAN và chính sách ICMP; không kết luận mất Internet chỉ từ Ping.')
    elif gw.get('status') == 'success' and ext.get('status') == 'success':
        if any(x['status'] == 'timeout' for x in dns) and not any(x['status'] == 'success' for x in dns):
            lines.extend(['Ưu tiên kiểm tra DNS: có kết nối IP tới hai đích nhưng truy vấn DNS báo timeout. Chưa đủ bằng chứng xác định nguyên nhân gốc.', 'Nếu chính sách mạng cho phép, thử đối chiếu bằng nslookup google.com 8.8.8.8. Chưa cần đổi cấu hình DNS.'])
        elif any(x['status'] == 'success' for x in dns):
            lines.append('Đã có truy vấn DNS thành công. Nếu vẫn không mở được website, kiểm tra phân giải tên miền bị lỗi, trình duyệt, Proxy và kết nối HTTPS; chưa thể kết luận toàn bộ DNS hoạt động.')
        elif dns:
            lines.append('DNS có lỗi hoặc kết quả chưa rõ. Kiểm tra tên miền thực tế bị lỗi và thử nslookup google.com để đối chiếu.')
        else:
            lines.extend(['Có kết nối IP tới Gateway và địa chỉ bên ngoài đã kiểm tra. Nếu website vẫn lỗi, ưu tiên kiểm tra DNS; chưa đủ bằng chứng kết luận DNS lỗi.', 'Chạy nslookup google.com và gửi kết quả.'])
    elif not gateway:
        lines.append('Chưa đủ thông tin cấu hình Gateway. Gửi kết quả ipconfig của card đang sử dụng.')
    elif not gw or gw.get('status') == 'unknown':
        lines.append(f'Bước tiếp theo: ping {gateway} và gửi kết quả.')
    elif not ext or ext.get('status') == 'unknown':
        lines.append('Bước tiếp theo: ping 8.8.8.8 và gửi kết quả.')
    else:
        lines.append('Chưa đủ thông tin xác định nguyên nhân. Gửi thông báo lỗi hiện tại.')
    return '\n'.join(lines)


def is_status_question(question):
    q = normalized(question)
    return any(x in q for x in ('tinh trang mang', 'trang thai mang', 'tinh trang su co', 'trang thai su co'))


def guided(question, state):
    if state['resolved'] and (is_status_question(question) or is_summary(question)):
        return ('resolved_status', 'Theo thông tin bạn cung cấp trước đó, sự cố đã được khắc phục. Tôi chưa có dữ liệu kiểm tra mới để xác nhận trạng thái mạng hiện tại. Nếu lỗi xuất hiện lại, hãy cung cấp thông báo lỗi mới.')
    if is_new_issue(question) and any(x in normalized(question) for x in ('khong ket noi duoc wi-fi', 'khong ket noi duoc wifi')):
        return ('new_wifi_issue', 'Đây là sự cố kết nối Wi-Fi mới. Hãy kiểm tra Wi-Fi đã bật chưa, máy có nhìn thấy tên mạng (SSID) không và thông báo lỗi khi kết nối là gì. Chưa cần thay đổi IP hoặc DNS.')
    if is_new_issue(question):
        return ('new_network_issue', 'Chưa đủ thông tin xác định nguyên nhân sự cố mới. Hãy chạy ipconfig trong CMD và gửi kết quả của card mạng đang sử dụng. Chưa cần thay đổi cấu hình mạng.')
    if is_summary(question) or is_status_question(question):
        return ('diagnosis_summary', summarize(state))
    return None
