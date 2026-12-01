#!/usr/bin/env python3

import struct
from pathlib import Path

DB = Path("analysis/mount/iPod_Control/iTunes/iTunesDB")
MOUNT = Path("analysis/mount")
data = DB.read_bytes()

FIELD_NAMES = {
    1: "title",
    2: "location",
    3: "album",
    4: "artist",
    5: "genre",
    6: "filetype",
    12: "composer",
}

def u32(offset):
    return struct.unpack_from("<I", data, offset)[0]

def record(offset, limit):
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

def decode_mhod(offset, size, header):
    payload = data[offset + header:offset + size]

    if len(payload) < 16:
        raise ValueError(f"Short mhod payload at 0x{offset:X}")

    string_type, text_bytes, encoding, reserved = (
        struct.unpack_from("<IIII", payload, 0)
    )

    if text_bytes > len(payload) - 16:
        raise ValueError(
            f"Text length exceeds payload at 0x{offset:X}"
        )

    raw = payload[16:16 + text_bytes]

    if encoding != 1:
        return f"[unsupported encoding {encoding}]"

    return raw.decode("utf-16le", errors="replace").rstrip("\x00")

def ipod_path_exists(location):
    # iTunesDB location uses colon-separated path components.
    parts = [part for part in location.split(":") if part]
    candidate = MOUNT.joinpath(*parts)
    return candidate.is_file(), candidate

# Section type 1: track list
section_offset = 0x2DE
list_offset = section_offset + 96
list_header = u32(list_offset + 4)
track_count = u32(list_offset + 8)

offset = list_offset + list_header
tracks = []

for index in range(track_count):
    tag, header, size = record(offset, len(data))

    if tag != b"mhit":
        raise ValueError(f"Expected mhit at 0x{offset:X}")

    track_end = offset + size
    child_offset = offset + header
    fields = {}

    while child_offset < track_end:
        child_tag, child_header, child_size = record(
            child_offset, track_end
        )

        if child_tag != b"mhod":
            raise ValueError(
                f"Unexpected {child_tag!r} at 0x{child_offset:X}"
            )

        metadata_type = u32(child_offset + 12)
        value = decode_mhod(
            child_offset,
            child_offset + child_size,
            child_header,
        )

        field_name = FIELD_NAMES.get(
            metadata_type, f"type_{metadata_type}"
        )
        fields[field_name] = value

        child_offset += child_size

    tracks.append(fields)
    offset = track_end

print(f"Tracks extracted: {len(tracks)}\n")

for index, track in enumerate(tracks, 1):
    print(f"{index:02d}. {track.get('title', '(no title)')}")
    print(f"    Artist:   {track.get('artist', '')}")
    print(f"    Composer: {track.get('composer', '')}")
    print(f"    Album:    {track.get('album', '')}")
    print(f"    Genre:    {track.get('genre', '')}")
    print(f"    Format:   {track.get('filetype', '')}")

    location = track.get("location", "")
    exists, path = ipod_path_exists(location)

    print(f"    Location: {location}")
    print(f"    File:     {'FOUND' if exists else 'NOT FOUND'}")
    print()
