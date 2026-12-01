#!/usr/bin/env python3

import struct
from pathlib import Path

DB = Path("analysis/mount/iPod_Control/iTunes/iTunesDB")
data = DB.read_bytes()


def u32(offset):
    return struct.unpack_from("<I", data, offset)[0]


def read_record(offset, limit):
    if offset + 12 > limit:
        raise ValueError(f"Truncated record at 0x{offset:X}")

    tag = data[offset:offset + 4]
    header = u32(offset + 4)
    size = u32(offset + 8)

    if header < 12 or size < header:
        raise ValueError(f"Invalid record at 0x{offset:X}")

    if offset + size > limit:
        raise ValueError(f"Record exceeds boundary at 0x{offset:X}")

    return tag, header, size


def inspect_section(section_offset):
    section_tag, section_header, section_size = read_record(
        section_offset, len(data)
    )

    if section_tag != b"mhsd":
        raise ValueError("Expected mhsd")

    section_type = u32(section_offset + 12)
    section_end = section_offset + section_size

    list_offset = section_offset + section_header

    # mhlp is a list container:
    # +0x00 = tag
    # +0x04 = header size
    # +0x08 = item count (NOT total size)
    list_tag = data[list_offset:list_offset + 4]
    list_header = u32(list_offset + 4)
    count = u32(list_offset + 8)

    if list_tag != b"mhlp":
        raise ValueError(
            f"Expected mhlp at 0x{list_offset:X}, got {list_tag!r}"
        )

    if list_header < 12 or list_offset + list_header > section_end:
        raise ValueError("Invalid mhlp header boundary")

    item_offset = list_offset + list_header

    print(f"\n{'=' * 72}")
    print(f"SECTION type={section_type} offset=0x{section_offset:X}")
    print(
        f"  mhlp offset=0x{list_offset:X} "
        f"header={list_header} count={count}"
    )

    for playlist_index in range(count):
        tag, header, size = read_record(item_offset, section_end)

        if tag != b"mhyp":
            raise ValueError(
                f"Expected mhyp at 0x{item_offset:X}, got {tag!r}"
            )

        playlist_end = item_offset + size
        child_offset = item_offset + header

        print(
            f"\n  PLAYLIST [{playlist_index}] "
            f"offset=0x{item_offset:X} "
            f"header={header} size={size}"
        )

        child_index = 0

        while child_offset < playlist_end:
            child_tag, child_header, child_size = read_record(
                child_offset, playlist_end
            )

            print(
                f"    [{child_index:02d}] "
                f"{child_tag.decode('ascii', errors='replace')} "
                f"offset=0x{child_offset:X} "
                f"header={child_header} size={child_size}"
            )

            if child_tag == b"mhod":
                print(
                    f"         metadata_type="
                    f"{u32(child_offset + 12)}"
                )

            elif child_tag == b"mhip":
                print("         Header words:")
                for rel in range(12, child_header, 4):
                    print(
                        f"           +0x{rel:02X}: "
                        f"0x{u32(child_offset + rel):08X}"
                    )

            child_offset += child_size
            child_index += 1

        if child_offset != playlist_end:
            raise ValueError("Playlist boundary mismatch")

        item_offset = playlist_end

    if item_offset != section_end:
        raise ValueError(
            f"Section boundary mismatch: "
            f"0x{item_offset:X} != 0x{section_end:X}"
        )


for section_offset in (0x3920, 0x5A42, 0x7B64):
    inspect_section(section_offset)
