import unittest
from network_diagnosis_engine import collect, guided, scope_history, summarize, normalized

NEW = 'Máy tính của tôi kết nối Wi-Fi nhưng không truy cập được website.'
SUMMARY = 'Hãy tổng hợp tất cả kết quả kiểm tra trước đó, xác định nguyên nhân có khả năng xảy ra nhất và hướng dẫn tôi khắc phục.'
IP = 'Windows IP Configuration Wireless LAN adapter Wi-Fi: IPv4 Address. . . : 192.168.1.222 Subnet Mask . . . : 255.255.255.0 Default Gateway . : 192.168.1.1'
PING = 'Pinging 192.168.1.1 with 32 bytes of data: Reply from 192.168.1.1: bytes=32 time=1ms TTL=64 Packets: Sent = 4, Received = 4, Lost = 0 (0% loss) Minimum = 1ms, Maximum = 3ms, Average = 1ms Pinging 8.8.8.8 with 32 bytes of data: Reply from 8.8.8.8: bytes=32 time=51ms TTL=113 Packets: Sent = 4, Received = 4, Lost = 0 (0% loss) Minimum = 50ms, Maximum = 51ms, Average = 50ms'
TIMEOUT = r'C:\Users\LENOVO>nslookup google.com Server: UnKnown Address: 192.168.1.1 DNS request timed out. DNS request timed out. *** Request to UnKnown timed-out'
DNS_OK = r'C:\Users\LENOVO>nslookup google.com Server: UnKnown Address: 192.168.1.1 Non-authoritative answer: Name: google.com Addresses: 2404:6800:4016:80e::200e 142.250.197.238'
TESTNET = 'Pinging 192.0.2.1 with 32 bytes of data: Request timed out. Packets: Sent = 4, Received = 0, Lost = 4 (100% loss)'
DNS_TESTNET = r'C:\Users\LENOVO>nslookup google.com 192.0.2.1 Server: UnKnown Address: 192.0.2.1 Non-authoritative answer: Name: google.com Addresses: 142.250.197.238'
NX = r'C:\Users\LENOVO>nslookup netai-test.invalid Server: UnKnown Address: 192.168.1.1 *** UnKnown can\'t find netai-test.invalid: Non-existent domain'.replace("\\'", "'")
RESOLVED = 'Đã khắc phục được lỗi.'

def resolved(text):
    # Isolated engine test callback, not a substitute for the real manager tests.
    return normalized(text) == normalized(RESOLVED)

def history(*messages):
    return [item for msg in messages for item in ({'role':'user','content':msg}, {'role':'assistant','content':'AI reply'})]

def state(*messages, question=SUMMARY):
    return collect(history(*messages), question, resolved)

class EngineTests(unittest.TestCase):
    def test_ip(self):
        s = state(IP)
        self.assertEqual((s['adapter'],s['ipv4'],s['mask'],s['gateway'],s['same_subnet']), ('Wi-Fi','192.168.1.222','255.255.255.0','192.168.1.1',True))
    def test_ping(self):
        s = state(IP,PING)
        self.assertEqual(s['pings']['192.168.1.1'], {'status':'success','loss':0})
        self.assertEqual(s['pings']['8.8.8.8']['status'],'success')
    def test_no_dns(self):
        a = summarize(state(IP,PING))
        self.assertIn('nslookup google.com',a)
        self.assertIn('chưa đủ bằng chứng kết luận DNS lỗi',a)
    def test_timeout(self):
        a = summarize(state(IP,PING,TIMEOUT))
        self.assertIn('Ưu tiên kiểm tra DNS:',a)
        self.assertIn('timeout',a)
        self.assertIn('nslookup google.com 8.8.8.8',a)
    def test_dns_success(self):
        a = summarize(state(IP,PING,DNS_OK))
        self.assertIn('Đã có truy vấn DNS thành công',a)
        self.assertIn('HTTPS',a)
    def test_new_issue(self):
        h = history(IP,PING,TIMEOUT)
        self.assertEqual(scope_history(h,NEW,resolved),[])
        s = collect(h,NEW,resolved)
        self.assertFalse(s['pings'])
        self.assertFalse(s['dns'])
        self.assertEqual(guided(NEW,s)[0],'new_network_issue')
    def test_old_tests_excluded(self):
        s = state(TESTNET,DNS_TESTNET,NEW,IP,PING)
        self.assertNotIn('192.0.2.1',s['pings'])
        self.assertFalse(s['dns'])
    def test_special_targets(self):
        s = state(IP,TESTNET,DNS_TESTNET,NX)
        self.assertFalse(s['pings'])
        self.assertFalse(s['dns'])
    def test_unreachable(self):
        raw = 'Pinging 192.168.1.1 with 32 bytes of data: Reply from 192.168.1.222: Destination host unreachable. Packets: Sent = 4, Received = 4, Lost = 0 (0% loss)'
        self.assertEqual(state(IP,raw)['pings']['192.168.1.1']['status'],'failed')
    def test_no_echo_from_other_target(self):
        raw = 'Pinging 192.168.1.1 with 32 bytes of data: Reply from 192.168.1.222: bytes=32 time=1ms TTL=64'
        self.assertEqual(state(IP,raw)['pings']['192.168.1.1']['status'],'unknown')
    def test_ai_text_not_evidence(self):
        s = collect([{'role':'assistant','content':IP+' '+PING}],SUMMARY,resolved)
        self.assertIsNone(s['gateway'])
        self.assertFalse(s['pings'])
    def test_command_not_result(self):
        self.assertFalse(state(IP,'nslookup google.com 192.168.1.1')['dns'])
    def test_resolved(self):
        s = state(IP,PING,TIMEOUT,RESOLVED)
        self.assertTrue(s['resolved'])
        self.assertFalse(s['dns'])
        self.assertIn('được khắc phục',summarize(s))
    def test_new_ip(self):
        s = state(IP,PING,TIMEOUT,IP.replace('192.168.1.222','192.168.1.223'))
        self.assertFalse(s['pings'])
        self.assertFalse(s['dns'])
    def test_latest_dns(self):
        s = state(IP,PING,TIMEOUT,DNS_OK)
        self.assertEqual(len(s['dns']),1)
        self.assertIn('thành công',summarize(s))
    def test_summary_route(self):
        self.assertEqual(guided(SUMMARY,state(IP,PING))[0],'diagnosis_summary')
    def test_normal_question(self):
        q = 'DNS là gì?'
        self.assertIsNone(guided(q,state(IP,PING,question=q)))

if __name__ == '__main__':
    unittest.main(verbosity=2)
