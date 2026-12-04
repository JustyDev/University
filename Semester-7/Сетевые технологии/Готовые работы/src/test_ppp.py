"""Проверки формата PPP, эталонных CRC и обнаружения повреждений."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ppp_frame import PPPFrame, crc16

class PPPTests(unittest.TestCase):
    def test_reference_crc16(self):
        self.assertEqual(crc16(b'123456789', 0x8408) ^ 0xffff, 0x906e)
        self.assertEqual(crc16(b'123456789', 0xa001), 0x4b37)
    def test_hello_length(self):
        self.assertEqual(len(PPPFrame(0x21,b'HELLO').pack()),13)
    def test_roundtrip(self):
        for mode in ('ppp16','ppp32','lab16'):
            for payload in (b'',b'HELLO',bytes(range(256))):
                f=PPPFrame(0x57,payload,mode)
                parsed=PPPFrame.unpack(f.pack(),mode)
                self.assertEqual(parsed.payload,payload)
                self.assertEqual(parsed.protocol,0x57)
                self.assertTrue(parsed.valid)
    def test_corruption(self):
        raw=bytearray(PPPFrame(0x21,b'HELLO').pack())
        raw[5]^=1
        self.assertFalse(PPPFrame.unpack(raw).valid)
    def test_invalid_framing(self):
        for wire in (b'',b'123',b'\x7e\x7d\x7e',b'\x7e\xff\x03\x7e'):
            with self.assertRaises(ValueError):
                PPPFrame.unpack(wire)
    def test_crcmod(self):
        import crcmod
        body=PPPFrame(0x21,b'HELLO').body()
        for polynomial,init,xor,mode in ((0x11021,0,0xffff,'ppp16'),(0x18005,0xffff,0,'lab16'),(0x104c11db7,0,0xffffffff,'ppp32')):
            reference=crcmod.mkCrcFun(polynomial,initCrc=init,rev=True,xorOut=xor)
            self.assertEqual(PPPFrame(0x21,b'HELLO',mode).calculate_fcs(),reference(body))
if __name__=='__main__': unittest.main(verbosity=2)
