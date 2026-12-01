#!/usr/bin/env python3

import struct
import sys
from pathlib import Path

path = Path(sys.argv[1])

data = path.read_bytes()

print(f"File: {path}")
print(f"Size: {len(data)} bytes")
print(f"Magic: {data[:4]!r}")
print()

if len(data) < 16:
    raise SystemExit("File too small")

magic = data[0:4]
header_length = struct.unpack_from("<I", data, 4)[0]
total_length = struct.unpack_from("<I", data, 8)[0]
field_0c = struct.unpack_from("<I", data, 12)[0]

print("Database Header")
print("----------------")
print(f"Magic:         {magic.decode('ascii', errors='replace')}")
print(f"Header length: {header_length}")
print(f"Total length:  {total_length}")
print(f"Field 0x0C:    {field_0c}")

print()
print("32-bit little-endian values")
print("----------------------------")

for offset in range(0, min(header_length, len(data)), 4):
    value = struct.unpack_from("<I", data, offset)[0]
    print(f"0x{offset:04X}: 0x{value:08X} ({value})")

print()
print("Four-character markers")
print("----------------------")

for offset in range(header_length, len(data) - 4):
    marker = data[offset:offset + 4]
    if all(32 <= b <= 126 for b in marker):
        if marker in (
            b"mhsd", b"mhlt", b"mhit",
            b"mhod", b"mhlp", b"mhyp",
            b"mhip", b"mhii", b"mhni",
            b"mhia", b"mhia"
        ):
            print(f"0x{offset:08X}: {marker.decode('ascii')}")
