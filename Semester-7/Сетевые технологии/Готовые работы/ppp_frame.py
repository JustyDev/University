"""Учебный кадр PPP: до согласования сжатия, ACCM=0, FCS-16."""
from dataclasses import dataclass, field
import struct
import zlib


def crc16(data, reflected_polynomial):
    """Побитовый расчёт отражённого CRC с начальным регистром 0xFFFF."""
    register = 0xffff
    for octet in data:
        register ^= octet
        for _ in range(8):
            register = (register >> 1) ^ (reflected_polynomial if register & 1 else 0)
    return register


def stuff(data):
    """Экранируем флаг и escape-байт; ACCM=0 согласован заранее."""
    result = bytearray()
    for octet in data:
        if octet in (0x7d, 0x7e):
            result.extend((0x7d, octet ^ 0x20))
        else:
            result.append(octet)
    return bytes(result)


def unstuff(data):
    result = bytearray()
    escaped = False
    for octet in data:
        if octet == 0x7e:
            raise ValueError("Внутренний флаг")
        if escaped:
            result.append(octet ^ 0x20)
            escaped = False
        elif octet == 0x7d:
            escaped = True
        else:
            result.append(octet)
    if escaped:
        raise ValueError("Оборванная escape-последовательность")
    return bytes(result)


@dataclass
class PPPFrame:
    protocol: int
    payload: bytes
    mode: str = "ppp16"
    fcs: int = field(default=0, init=False)
    valid: bool = field(default=True, init=False)

    def __post_init__(self):
        if self.mode not in ("ppp16", "ppp32", "lab16"):
            raise ValueError("Неизвестный режим CRC")
        if not isinstance(self.protocol, int) or not 0 <= self.protocol <= 0xffff:
            raise ValueError("Протокол должен помещаться в два байта")
        if not isinstance(self.payload, bytes):
            raise TypeError("Payload должен иметь тип bytes")

    def body(self):
        # Protocol — network byte order; FCS при упаковке — младшим байтом вперёд.
        return b'\xff\x03' + struct.pack('!H', self.protocol) + self.payload

    def calculate_fcs(self):
        data = self.body()
        if self.mode == "ppp16":
            self.fcs = crc16(data, 0x8408) ^ 0xffff
        elif self.mode == "lab16":
            # 0xA001 — отражённая запись заданного в методичке 0x8005.
            try:
                from crcmod import mkCrcFun
            except ImportError:
                self.fcs = crc16(data, 0xA001)
            else:
                self.fcs = mkCrcFun(0x18005, initCrc=0xffff, rev=True, xorOut=0)(data)
        elif self.mode == "ppp32":
            self.fcs = zlib.crc32(data)
        else:
            raise ValueError("Неизвестный режим CRC")
        return self.fcs

    def pack(self):
        """FCS считается до экранирования и не включает граничные флаги."""
        size = 4 if self.mode == "ppp32" else 2
        trailer = self.calculate_fcs().to_bytes(size, "little")
        self.valid = True
        return b'\x7e' + stuff(self.body() + trailer) + b'\x7e'

    @classmethod
    def unpack(cls, data, mode="ppp16"):
        """Разбираем несжатый кадр; повреждённый FCS отмечаем флагом valid."""
        if data[:1] != b'\x7e' or data[-1:] != b'\x7e':
            raise ValueError("Отсутствует граница кадра")
        raw = unstuff(data[1:-1])
        size = 4 if mode == "ppp32" else 2
        if len(raw) < 4 + size or raw[:2] != b'\xff\x03':
            raise ValueError("Неполный кадр или неподдерживаемый заголовок")
        frame = cls(int.from_bytes(raw[2:4], "big"), raw[4:-size], mode)
        received = int.from_bytes(raw[-size:], "little")
        frame.valid = frame.calculate_fcs() == received
        frame.fcs = received
        return frame

    def display(self):
        return (f"address=ff control=03 protocol={self.protocol:04x} "
                f"data={self.payload!r} FCS={self.fcs:04x} "
                f"check={'OK' if self.valid else 'ERROR'}")


if __name__ == "__main__":
    for protocol, data in [(0x21, b'HELLO'), (0x57, b'HELLO'),
                           (0x21, b'HELLO\x00\x00'), (0x21, b'JELLO')]:
        wire = PPPFrame(protocol, data).pack()
        print(len(wire), wire.hex(" "), PPPFrame.unpack(wire).display())
    wire = bytearray(PPPFrame(0x21, b'HELLO').pack())
    wire[5] ^= 1
    print(PPPFrame.unpack(wire).display())
    for mode in ("lab16", "ppp32"):
        wire = PPPFrame(0x21, b'HELLO', mode).pack()
        print(mode, PPPFrame.unpack(wire, mode).display())
