"""Вариант 16: преобразование шести IPv4 с независимой проверкой ipaddress."""
from ipaddress import IPv4Address
import json
from pathlib import Path
DECIMAL = ['167.130.147.180', '90.221.146.229', '20.39.173.210']
BINARY = ['01010001.01010111.11010010.10000100',
          '11011001.10111011.11010111.11001000',
          '01100001.01100110.10001001.11010011']
def calculate():
    rows = []
    for value in DECIMAL + BINARY:
        binary_input = value in BINARY
        octets = [int(x, 2 if binary_input else 10) for x in value.split('.')]
        decimal = '.'.join(map(str, octets))
        binary = '.'.join(f'{x:08b}' for x in octets)
        assert int(IPv4Address(decimal)) == int(binary.replace('.', ''), 2)
        rows.append(dict(input=value, decimal=decimal, binary=binary,
                         bits=[[int(c) for c in f'{x:08b}'] for x in octets]))
    return rows
if __name__ == '__main__':
    print(json.dumps(calculate(), ensure_ascii=False, indent=2))
