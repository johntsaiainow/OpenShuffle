#!/usr/bin/env python3
"""Inspect the Shuffle 3rd Gen iTunesSD binary database."""

import struct
from pathlib import Path

SD_PATH = Path("analysis/mount/iPod_Control/iTunes/iTunesSD")
MOUNT_PATH = Path("analysis/mount")


def u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def u64(data: bytes, offset: int) -> int:
    return struct.unpack_from("<Q", data, offset)[0]


def parse_itunessd(data: bytes) -> None:
    magic = data[0:4]
    if magic != b"bdhs":
        raise ValueError(f"Expected b'bdhs' magic, got {magic!r}")

    version = u32(data, 0x04)
    header_size = u32(data, 0x08)
    track_count = u32(data, 0x0C)
    playlist_count = u32(data, 0x10)
    hths_offset = u32(data, 0x24)
    hphs_offset = u32(data, 0x28)

    print(f"iTunesSD size: {len(data)} bytes")
    print(
        f"Header (bdhs): version=0x{version:08X}, size={header_size}, "
        f"tracks={track_count}, playlists={playlist_count}, "
        f"hths=0x{hths_offset:X}, hphs=0x{hphs_offset:X}\n"
    )

    if data[hths_offset:hths_offset + 4] != b"hths":
        raise ValueError(f"Expected b'hths' at 0x{hths_offset:X}")

    hths_tracks = u32(data, hths_offset + 0x08)
    track_offsets = [
        u32(data, hths_offset + 0x14 + 4 * i) for i in range(hths_tracks)
    ]

    print(f"Tracks (hths @ 0x{hths_offset:X}, count={hths_tracks}):")
    for idx, off in enumerate(track_offsets):
        if data[off:off + 4] != b"rths":
            raise ValueError(f"Expected b'rths' at 0x{off:X}")
        rec_size = u32(data, off + 0x04)
        start_ms = u32(data, off + 0x08)
        stop_ms = u32(data, off + 0x0C)
        codec_type = u32(data, off + 0x14)
        rel_path = data[off + 0x18:off + 0x118].split(b"\x00", 1)[0].decode(
            "ascii", errors="replace"
        )
        pregap = u32(data, off + 0x120)
        postgap = u32(data, off + 0x124)
        sample_count = u32(data, off + 0x128)
        album_id = u32(data, off + 0x138)
        track_num = u16(data, off + 0x13C)
        disc_num = u16(data, off + 0x13E)
        dbid = u64(data, off + 0x148)
        artist_id = u32(data, off + 0x150)

        disk_file = MOUNT_PATH / rel_path.lstrip("/")
        status = "FOUND" if disk_file.is_file() else "MISSING"
        print(
            f"  [{idx:02d}] @0x{off:04X} size={rec_size} type={codec_type} "
            f"ms={start_ms}..{stop_ms} disc={disc_num} track={track_num} "
            f"gapless=({pregap},{postgap},{sample_count}) "
            f"album_id={album_id} artist_id={artist_id} "
            f"dbid=0x{dbid:016X} {rel_path} [{status}]"
        )

    if data[hphs_offset:hphs_offset + 4] != b"hphs":
        raise ValueError(f"Expected b'hphs' at 0x{hphs_offset:X}")

    hphs_playlists = u32(data, hphs_offset + 0x08)
    pl_offsets = [
        u32(data, hphs_offset + 0x14 + 4 * i) for i in range(hphs_playlists)
    ]

    print(f"\nPlaylists (hphs @ 0x{hphs_offset:X}, count={hphs_playlists}):")
    for idx, off in enumerate(pl_offsets):
        if data[off:off + 4] != b"lphs":
            raise ValueError(f"Expected b'lphs' at 0x{off:X}")
        rec_size = u32(data, off + 0x04)
        item_count = u32(data, off + 0x08)
        track_count_pl = u32(data, off + 0x0C)
        pid = u64(data, off + 0x10)
        pl_type = u32(data, off + 0x18)
        indices = [
            u32(data, off + 0x2C + 4 * i) for i in range(item_count)
        ]
        print(
            f"  [{idx:02d}] @0x{off:04X} size={rec_size} type={pl_type} "
            f"items={item_count}/{track_count_pl} pid=0x{pid:016X} "
            f"tracks={indices}"
        )


def main() -> None:
    parse_itunessd(SD_PATH.read_bytes())


if __name__ == "__main__":
    main()
