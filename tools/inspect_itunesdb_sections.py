#!/usr/bin/env python3

import struct
from pathlib import Path

DB = Path("analysis/mount/iPod_Control/iTunes/iTunesDB")
data = DB.read_bytes()

def u32(offset):
    return struct.unpack_from("<I", data, offset)[0]

def tag(offset):
    return data[offset:offset + 4].decode(
        "ascii", errors="replace"
    )

def record(offset, limit):
    if offset + 12 > limit:
        raise ValueError(f"Truncated record at 0x{offset:X}")

    name = tag(offset)
    header_size = u32(offset + 4)
    total_size = u32(offset + 8)

    if header_size < 12:
        raise ValueError(
            f"Invalid header size {header_size} at 0x{offset:X}"
        )

    if total_size < header_size:
        raise ValueError(
            f"Invalid total size {total_size} at 0x{offset:X}"
        )

    if offset + total_size > limit:
        raise ValueError(
            f"{name} exceeds boundary at 0x{offset:X}"
        )

    return name, header_size, total_size

# Each list container has:
# tag + header_size + item_count
LIST_TYPES = {
    "mhla": "mhia",
    "mhlt": "mhit",
    "mhlp": "mhyp",
}

offset = u32(4)
database_end = len(data)
section_index = 0

print(f"Database size: {database_end}")
print()

while offset < database_end:
    name, header_size, total_size = record(
        offset, database_end
    )

    if name != "mhsd":
        raise ValueError(
            f"Expected mhsd at 0x{offset:X}, got {name}"
        )

    section_type = u32(offset + 12)
    section_end = offset + total_size

    print(
        f"SECTION {section_index}: "
        f"type={section_type}, "
        f"offset=0x{offset:X}, "
        f"size={total_size}"
    )

    list_offset = offset + header_size

    list_name = tag(list_offset)
    list_header_size = u32(list_offset + 4)
    item_count = u32(list_offset + 8)

    print(
        f"  LIST {list_name}: "
        f"header={list_header_size}, "
        f"items={item_count}"
    )

    expected_child = LIST_TYPES.get(list_name)

    if expected_child is None:
        raise ValueError(
            f"Unknown list type {list_name} "
            f"at 0x{list_offset:X}"
        )

    child_offset = list_offset + list_header_size

    for index in range(item_count):
        child_name, child_header, child_size = record(
            child_offset, section_end
        )

        if child_name != expected_child:
            raise ValueError(
                f"Expected {expected_child}, got {child_name} "
                f"at 0x{child_offset:X}"
            )

        print(
            f"    [{index:02d}] {child_name} "
            f"offset=0x{child_offset:X} "
            f"header={child_header} "
            f"size={child_size}"
        )

        child_offset += child_size

    print(f"  Children end: 0x{child_offset:X}")
    print(f"  Section end:  0x{section_end:X}")

    if child_offset != section_end:
        print(
            f"  WARNING: {section_end - child_offset} "
            "unaccounted bytes"
        )

    print()

    offset = section_end
    section_index += 1

print(f"Sections parsed: {section_index}")
print(f"Final offset: 0x{offset:X}")
