"""Эмуляция PPP: передача кадров через pipe, PCAP для Wireshark и чтение Scapy.

DLT_PPP (9) хранит PPP body без флагов и FCS. Оригинальные HDLC-кадры
с FCS остаются в wire.bin; они проверяются при приёме и повторном разборе.
"""
import os
import struct
import time
from pathlib import Path
from scapy.all import IP, IPv6, UDP, Raw, rdpcap
from ppp_frame import PPPFrame

ROOT = Path(__file__).resolve().parent


def capture():
    packets = [
        (0x0021, bytes(IP(src='192.0.2.16', dst='192.0.2.1') /
                       UDP(sport=16000, dport=16001) / Raw(b'HELLO'))),
        (0x0057, bytes(IPv6(src='2001:db8::16', dst='2001:db8::1') /
                       UDP(sport=16000, dport=16001) / Raw(b'HELLO'))),
    ]
    rx, tx = os.pipe()
    for protocol, payload in packets:
        os.write(tx, PPPFrame(protocol, payload).pack())
    os.close(tx)
    with os.fdopen(rx, 'rb') as channel:
        stream = channel.read()
    (ROOT / 'wire.bin').write_bytes(stream)
    with (ROOT / 'ppp.pcap').open('wb') as out:
        out.write(struct.pack('<IHHIIII', 0xa1b2c3d4, 2, 4, 0, 0, 65535, 9))
        for raw in stream.split(b'\x7e'):
            if not raw:
                continue
            frame = PPPFrame.unpack(b'\x7e' + raw + b'\x7e')
            if not frame.valid:
                raise ValueError('Ошибка FCS принятого кадра')
            body = frame.body()
            now = time.time_ns() // 1000
            out.write(struct.pack('<IIII', now // 1000000, now % 1000000,
                                  len(body), len(body)))
            out.write(body)
            print('RECEIVED:', frame.display())


def read_with_scapy():
    frames = [PPPFrame.unpack(b'\x7e' + raw + b'\x7e')
              for raw in (ROOT / 'wire.bin').read_bytes().split(b'\x7e') if raw]
    packets = rdpcap(str(ROOT / 'ppp.pcap'))
    if len(packets) != len(frames):
        raise ValueError('Число записей PCAP отличается от исходного потока')
    for packet, frame in zip(packets, frames):
        if bytes(packet) != frame.body():
            raise ValueError('PCAP не соответствует исходному кадру')
        print('SCAPY:', packet.summary())
        # Восстанавливаем кадр из body PCAP и полученного из канала FCS.
        from ppp_frame import stuff
        wire = b'\x7e' + stuff(bytes(packet) + frame.fcs.to_bytes(2, 'little')) + b'\x7e'
        print('UNPACK:', PPPFrame.unpack(wire).display())


if __name__ == '__main__':
    capture()
    read_with_scapy()
