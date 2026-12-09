from network_tool_router import route

cases = [
 ('Máy có IP 192.168.1.130/26. Tính Network, Broadcast, dải Host và số Host sử dụng được.', 'calculate_subnet','192.168.1.191'),
 ('/28 mask nhiêu?', 'prefix_to_mask','255.255.255.240'),
 ('Chia 10.20.0.0/16 thành 4 subnet bằng nhau.', 'split_subnet','10.20.192.0/18'),
 ('Chia 172.24.8.0/22 thành 8 mạng con bằng nhau.', 'split_subnet','172.24.11.128/25'),
 ('Rút gọn 2001:0db8:0000:0000:0000:0000:0000:000a.', 'ipv6_format','2001:db8::a'),
 ('192.168.1.130 và 192.168.1.200 có cùng subnet /26 không?', 'same_subnet','khác mạng con'),
 ('Tính subnet mask và host của 192.168.1.0/31', 'calculate_subnet','điểm-điểm'),
 ('Tính Network 999.1.1.1/24', 'clarification','chưa hợp lệ'),
 ('Chia 10.20.0.0/16 thành 3 subnet', 'clarification','chưa hợp lệ'),
 ('Chia 10.20.0.0/16 thành 128 subnet', 'clarification','64'),
]
for q, name, expected in cases:
    got=route(q)
    assert got and got[0]==name and expected in got[1], (q,got)
    print('[PASS]',name,q)
for q in ['Ping 8.8.8.8 thành công nhưng không vào được website', 'Máy nhận IP 169.254.10.20 thì bị lỗi gì?', 'ipconfig', 'Cách nấu phở bò?', 'Máy không kết nối được mạng, IP 192.168.1.130/26', 'IPv6 là gì?', 'Tính subnet']:
    assert route(q) is None, q
    print('[PASS] LLM route:',q)
print('ALL 17 ROUTER TESTS PASSED')
