#!/usr/bin/env python3

import struct
from pathlib import Path

DB = Path("analysis/mount/iPod_Control/iTunes/iTunesDB")
data = DB.read_bytes()

def u32(offset):
    return struct.unpack_from("<I", data, offset)[0]

def record(offset, limit):
    if offset + 12 > limit:
        raise ValueError(f"Truncated record at 0x{offset:X}")

    name = data[offset:offset+4].decode("ascii", errors="replace")
    header = u32(offset + 4)
    size = u32(offset + 8)

    if header < 12 or size < header:
        raise ValueError(f"Invalid {name} at 0x{offset:X}")

    if offset + size > limit:
        raise ValueError(f"{name} exceeds parent boundary")

    return name, header, size

# Locate the track list.
section = 0x2DE
list_offset = section + 96
list_header = u32(list_offset + 4)
track_count = u32(list_offset + 8)

offset = list_offset + list_header

print(f"Track count: {track_count}\n")

for track_index in range(track_count):
    name, header, size = record(offset, len(data))

    if name != "mhit":
        raise ValueError(f"Expected mhit at 0x{offset:X}, got {name}")

    track_end = offset + size
    child_offset = offset + header

    print(
        f"TRACK {track_index:02d}: "
        f"offset=0x{offset:X}, "
        f"header={header}, size={size}"
    )

    metadata_index = 0

    while child_offset < track_end:
        child_name, child_header, child_size = record(
            child_offset, track_end
        )

        if child_name != "mhod":
            print(
                f"  Unexpected child {child_name} "
                f"at 0x{child_offset:X}"
            )
            break

        metadata_type = u32(child_offset + 12)

        print(
            f"  [{metadata_index:02d}] mhod "
            f"type={metadata_type:3d} "
            f"offset=0x{child_offset:X} "
            f"header={child_header:3d} "
            f"size={child_size:5d}"
        )

        child_offset += child_size
        metadata_index += 1

    print(f"  Metadata records: {metadata_index}")
    print(f"  Track end: 0x{track_end:X}\n")

    offset = track_end

print(f"Track list end: 0x{offset:X}")
