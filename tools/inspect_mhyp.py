#!/usr/bin/env python3

import struct
from pathlib import Path

DB = Path("analysis/mount/iPod_Control/iTunes/iTunesDB")
data = DB.read_bytes()

def u32(offset):
    return struct.unpack_from("<I", data, offset)[0]

def inspect_section(offset):
    tag = data[offset:offset + 4]
    header = u32(offset + 4)
    size = u32(offset + 8)
    section_type = u32(offset + 12)

    print(f"\nSECTION {section_type} @ 0x{offset:X}")
    print(f"  tag={tag!r}, header={header}, size={size}")

    list_offset = offset + header
    list_tag = data[list_offset:list_offset + 4]
    list_header = u32(list_offset + 4)
    count = u32(list_offset + 8)

    print(f"  list={list_tag!r}, header={list_header}, count={count}")

    item_offset = list_offset + list_header
    section_end = offset + size

    for index in range(count):
        item_tag = data[item_offset:item_offset + 4]
        item_header = u32(item_offset + 4)
        item_size = u32(item_offset + 8)

        if item_tag != b"mhyp":
            raise ValueError(
                f"Expected mhyp at 0x{item_offset:X}"
            )

        print(
            f"    [{index}] mhyp @ 0x{item_offset:X} "
            f"header={item_header} size={item_size}"
        )

        print("      Header words:")
        for rel in range(12, item_header, 4):
            print(
                f"        +0x{rel:02X}: "
                f"0x{u32(item_offset + rel):08X}"
            )

        item_offset += item_size

    if item_offset != section_end:
        raise ValueError(
            f"Section boundary mismatch: "
            f"0x{item_offset:X} != 0x{section_end:X}"
        )

# Known section offsets from validated iTunesDB traversal.
for offset in (0x3920, 0x5A42, 0x7B64):
    inspect_section(offset)
