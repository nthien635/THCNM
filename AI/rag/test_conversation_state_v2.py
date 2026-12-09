import unittest
from network_diagnosis_engine import collect, guided, normalized

IP = 'Windows IP Configuration Wireless LAN adapter Wi-Fi: IPv4 Address. . . : 192.168.1.222 Subnet Mask . . . : 255.255.255.0 Default Gateway . : 192.168.1.1'
PING = 'Pinging 192.168.1.1 with 32 bytes of data: Reply from 192.168.1.1: bytes=32 time=1ms TTL=64 Packets: Sent = 4, Received = 4, Lost = 0 (0% loss) Pinging 8.8.8.8 with 32 bytes of data: Reply from 8.8.8.8: bytes=32 time=51ms TTL=113 Packets: Sent = 4, Received = 4, Lost = 0 (0% loss)'
DNS = 'nslookup google.com Server: UnKnown Address: 192.168.1.1 DNS request timed out.'
NEW = 'Máy tính của tôi kết nối Wi-Fi nhưng không truy cập được website.'
WIFI = 'Máy tính của tôi không kết nối được Wi-Fi.'
RESOLVED = 'Tôi đã khắc phục được lỗi.'
STATUS = 'Tình trạng mạng của tôi hiện tại như thế nào?'
SUMMARY = 'Hãy tổng hợp kết quả kiểm tra và chẩn đoán.'

def state(messages, question=SUMMARY):
    return collect([{'role':'user','content':m} for m in messages], question,
                   lambda text: normalized(text)==normalized(RESOLVED))

class StateTests(unittest.TestCase):
    def test_long_history(self):
        s = state([NEW, IP, PING, DNS] + ['DNS là gì?']*12)
        self.assertEqual(s['ipv4'],'192.168.1.222')
        self.assertEqual(s['pings']['8.8.8.8']['status'],'success')
        self.assertIn('Ưu tiên kiểm tra DNS',guided(SUMMARY,s)[1])
    def test_resolved_status(self):
        s = state([NEW, IP, PING, DNS, RESOLVED] + ['Cảm ơn']*8, STATUS)
        self.assertTrue(s['resolved'])
        self.assertEqual(guided(STATUS,s)[0],'resolved_status')
        self.assertFalse(s['dns'])
    def test_wifi_new(self):
        s = state([NEW, IP, PING, DNS, RESOLVED], WIFI)
        self.assertFalse(s['resolved'])
        self.assertIsNone(s['ipv4'])
        self.assertFalse(s['pings'])
        self.assertEqual(guided(WIFI,s)[0],'new_wifi_issue')
    def test_wifi_followup(self):
        s = state([NEW, IP, PING, DNS, WIFI, 'Tôi thấy tên Wi-Fi'], STATUS)
        self.assertFalse(s['dns'])
        self.assertIsNone(s['gateway'])
    def test_separate_histories(self):
        a = state([NEW, IP, PING, DNS]); b = state([])
        self.assertTrue(a['dns']); self.assertFalse(b['dns'])
        self.assertIsNone(b['ipv4'])
    def test_normal_question(self):
        q = 'DNS là gì?'
        self.assertIsNone(guided(q,state([IP,PING],q)))

if __name__ == '__main__':
    unittest.main(verbosity=2)
