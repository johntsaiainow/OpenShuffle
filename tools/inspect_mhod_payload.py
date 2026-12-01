#!/usr/bin/env python3

import struct
from pathlib import Path

DB = Path("analysis/mount/iPod_Control/iTunes/iTunesDB")
data = DB.read_bytes()

def u32(offset):
    return struct.unpack_from("<I", data, offset)[0]

def decode_candidate(raw, encoding):
    try:
        text = raw.decode(encoding)
        return repr(text[:100])
    except UnicodeDecodeError:
        return "<invalid>"

# First track
track_offset = 0x39A
track_header = u32(track_offset + 4)
track_size = u32(track_offset + 8)
track_end = track_offset + track_size

offset = track_offset + track_header

while offset < track_end:
    tag = data[offset:offset+4]
    header_size = u32(offset + 4)
    total_size = u32(offset + 8)

    if tag != b"mhod":
        raise ValueError(f"Unexpected tag at 0x{offset:X}")

    metadata_type = u32(offset + 12)
    payload_offset = offset + header_size
    payload = data[payload_offset:offset + total_size]

    print("\n" + "=" * 60)
    print(f"MHOD type: {metadata_type}")
    print(f"Offset:    0x{offset:X}")
    print(f"Header:    {header_size}")
    print(f"Total:     {total_size}")
    print(f"Payload:   {len(payload)} bytes")

    print("\nHeader fields:")
    for rel in (12, 16, 20):
        print(
            f"  +0x{rel:02X}: "
            f"0x{u32(offset + rel):08X}"
        )

    print("\nPayload hex:")
    print(payload.hex(" "))

    print("\nDecode candidates:")
    for encoding in ("utf-16le", "utf-16be", "utf-8"):
        print(f"  {encoding}: {decode_candidate(payload, encoding)}")

    offset += total_size
