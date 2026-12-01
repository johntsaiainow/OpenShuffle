#!/usr/bin/env python3
"""Offline validator and bit-for-bit iTunesSD builder prototype from iTunesDB."""

from __future__ import annotations

import argparse
import hashlib
import struct
from dataclasses import dataclass
from pathlib import Path

DEFAULT_DB = Path("analysis/mount/iPod_Control/iTunes/iTunesDB")
DEFAULT_SD = Path("analysis/mount/iPod_Control/iTunes/iTunesSD")
DEFAULT_MOUNT = Path("analysis/mount")

CODEC_BY_FTYPE = {
    b"M4A ": 2,
    b"MP4 ": 2,
    b"M4B ": 2,
    b"MP3 ": 1,
    b"WAV ": 4,
}


@dataclass(frozen=True)
class TrackEntry:
    track_id: int
    dbid: int
    path: str
    codec_type: int
    start_ms: int
    stop_ms: int
    pregap: int
    postgap: int
    sample_count: int
    album_id: int
    artist_id: int
    track_num: int
    disc_num: int


@dataclass(frozen=True)
class PlaylistEntry:
    title: str
    pid: int
    is_master: bool
    track_indices: tuple[int, ...]


def u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def u64(data: bytes, offset: int) -> int:
    return struct.unpack_from("<Q", data, offset)[0]


def read_record(data: bytes, offset: int, limit: int) -> tuple[bytes, int, int]:
    if offset + 12 > limit:
        raise ValueError(f"Truncated record at 0x{offset:X}")
    tag = data[offset:offset + 4]
    header = u32(data, offset + 4)
    size = u32(data, offset + 8)
    if header < 12 or size < header or offset + size > limit:
        raise ValueError(f"Invalid record {tag!r} at 0x{offset:X}")
    return tag, header, size


def decode_mhod_string(data: bytes, offset: int, header: int, size: int) -> str:
    payload = data[offset + header:offset + size]
    if len(payload) < 16:
        return ""
    _, text_bytes, encoding, _ = struct.unpack_from("<IIII", payload, 0)
    raw = payload[16:16 + text_bytes]
    if encoding == 1:
        return raw.decode("utf-16le", errors="replace").rstrip("\x00")
    if encoding == 2:
        return raw.decode("utf-8", errors="replace").rstrip("\x00")
    return ""


def parse_itunesdb(data: bytes) -> tuple[list[TrackEntry], list[PlaylistEntry]]:
    """Extract track and playlist tables from iTunesDB."""
    magic, db_header, db_size = read_record(data, 0, len(data))
    if magic != b"mhbd":
        raise ValueError(f"Expected mhbd header, got {magic!r}")

    tracks: list[TrackEntry] = []
    track_index_by_id: dict[int, int] = {}
    playlists: list[PlaylistEntry] = []

    offset = db_header
    limit = min(db_size, len(data))

    while offset < limit:
        tag, header, size = read_record(data, offset, limit)
        if tag != b"mhsd":
            raise ValueError(f"Expected mhsd at 0x{offset:X}, got {tag!r}")
        section_type = u32(data, offset + 12)
        section_end = offset + size
        list_offset = offset + header

        if section_type == 1:
            if data[list_offset:list_offset + 4] != b"mhlt":
                raise ValueError(f"Expected mhlt at 0x{list_offset:X}")
            list_header = u32(data, list_offset + 4)
            count = u32(data, list_offset + 8)
            pos = list_offset + list_header
            for idx in range(count):
                t_tag, t_hdr, t_sz = read_record(data, pos, section_end)
                if t_tag != b"mhit":
                    raise ValueError(f"Expected mhit at 0x{pos:X}")
                track_id = u32(data, pos + 0x10)
                ftype_raw = data[pos + 0x18:pos + 0x1C][::-1]
                codec_type = CODEC_BY_FTYPE.get(ftype_raw, 2)
                length_ms = u32(data, pos + 0x28)
                track_num = u32(data, pos + 0x2C)
                disc_num = u32(data, pos + 0x5C) or 1
                start_ms = u32(data, pos + 0x40)
                stop_ms = u32(data, pos + 0x44) or length_ms
                dbid = u64(data, pos + 0x70)
                pregap = u32(data, pos + 0xB8)
                sample_count = u32(data, pos + 0xBC)
                postgap = u32(data, pos + 0xC8)
                album_id = u32(data, pos + 0x120)
                artist_id = u32(data, pos + 0x1E0)

                location = ""
                c_pos = pos + t_hdr
                t_end = pos + t_sz
                while c_pos < t_end:
                    c_tag, c_hdr, c_sz = read_record(data, c_pos, t_end)
                    if c_tag == b"mhod" and u32(data, c_pos + 12) == 2:
                        location = decode_mhod_string(data, c_pos, c_hdr, c_sz)
                        break
                    c_pos += c_sz

                rel_path = "/" + "/".join(p for p in location.split(":") if p)
                track_index_by_id[track_id] = idx
                tracks.append(
                    TrackEntry(
                        track_id=track_id,
                        dbid=dbid,
                        path=rel_path,
                        codec_type=codec_type,
                        start_ms=start_ms,
                        stop_ms=stop_ms,
                        pregap=pregap,
                        postgap=postgap,
                        sample_count=sample_count,
                        album_id=album_id,
                        artist_id=artist_id,
                        track_num=track_num,
                        disc_num=disc_num,
                    )
                )
                pos += t_sz

        elif section_type == 2 and not playlists:
            if data[list_offset:list_offset + 4] != b"mhlp":
                raise ValueError(f"Expected mhlp at 0x{list_offset:X}")
            list_header = u32(data, list_offset + 4)
            count = u32(data, list_offset + 8)
            pos = list_offset + list_header
            for _ in range(count):
                p_tag, p_hdr, p_sz = read_record(data, pos, section_end)
                if p_tag != b"mhyp":
                    raise ValueError(f"Expected mhyp at 0x{pos:X}")
                is_master = data[pos + 0x14] == 1
                pid = u64(data, pos + 0x1C)
                title = ""
                indices: list[int] = []
                c_pos = pos + p_hdr
                p_end = pos + p_sz
                while c_pos < p_end:
                    c_tag, c_hdr, c_sz = read_record(data, c_pos, p_end)
                    if c_tag == b"mhod" and u32(data, c_pos + 12) == 1 and not title:
                        title = decode_mhod_string(data, c_pos, c_hdr, c_sz)
                    elif c_tag == b"mhip":
                        tid = u32(data, c_pos + 0x18)
                        if tid in track_index_by_id:
                            indices.append(track_index_by_id[tid])
                    c_pos += c_sz

                if is_master or indices:
                    playlists.append(
                        PlaylistEntry(
                            title=title,
                            pid=0 if is_master else pid,
                            is_master=is_master,
                            track_indices=tuple(indices),
                        )
                    )
                pos += p_sz

        offset = section_end

    return tracks, playlists


def build_itunessd(tracks: list[TrackEntry], playlists: list[PlaylistEntry]) -> bytes:
    """Serialize tracks and playlists into Shuffle 3rd Gen iTunesSD format."""
    bdhs_size = 0x40
    hths_offset = bdhs_size
    hths_size = 0x14 + 4 * len(tracks)

    track_records = bytearray()
    track_offsets: list[int] = []
    cur_off = hths_offset + hths_size

    for track in tracks:
        track_offsets.append(cur_off)
        rec = bytearray(0x174)
        struct.pack_into("<4sIIII", rec, 0x00, b"rths", 0x174, track.start_ms, track.stop_ms, 0)
        struct.pack_into("<I", rec, 0x14, track.codec_type)

        path_bytes = track.path.encode("ascii")
        if len(path_bytes) >= 256:
            raise ValueError(f"Track path exceeds 255 bytes: {track.path}")
        rec[0x18:0x18 + len(path_bytes)] = path_bytes

        struct.pack_into(
            "<IIII",
            rec,
            0x11C,
            1,
            track.pregap,
            track.postgap,
            track.sample_count,
        )
        struct.pack_into("<IHH", rec, 0x138, track.album_id, track.track_num, track.disc_num)
        struct.pack_into("<QI", rec, 0x148, track.dbid, track.artist_id)
        track_records.extend(rec)
        cur_off += len(rec)

    hphs_offset = cur_off
    hphs_size = 0x14 + 4 * len(playlists)
    cur_off += hphs_size

    playlist_records = bytearray()
    playlist_offsets: list[int] = []

    for pl in playlists:
        playlist_offsets.append(cur_off)
        rec_size = 0x2C + 4 * len(pl.track_indices)
        rec = bytearray(rec_size)
        pl_type = 1 if pl.is_master else 2
        struct.pack_into(
            "<4sIIIQI",
            rec,
            0x00,
            b"lphs",
            rec_size,
            len(pl.track_indices),
            len(pl.track_indices),
            pl.pid,
            pl_type,
        )
        for i, idx in enumerate(pl.track_indices):
            struct.pack_into("<I", rec, 0x2C + 4 * i, idx)
        playlist_records.extend(rec)
        cur_off += rec_size

    out = bytearray()

    bdhs = bytearray(bdhs_size)
    struct.pack_into(
        "<4sIIII",
        bdhs,
        0x00,
        b"bdhs",
        0x02000003,
        bdhs_size,
        len(tracks),
        len(playlists),
    )
    struct.pack_into("<III", bdhs, 0x20, len(tracks), hths_offset, hphs_offset)
    out.extend(bdhs)

    hths = bytearray(hths_size)
    struct.pack_into("<4sII", hths, 0x00, b"hths", hths_size, len(tracks))
    for i, off in enumerate(track_offsets):
        struct.pack_into("<I", hths, 0x14 + 4 * i, off)
    out.extend(hths)
    out.extend(track_records)

    hphs = bytearray(hphs_size)
    struct.pack_into("<4sIIII", hphs, 0x00, b"hphs", hphs_size, len(playlists), 0x0001FFFF, 0x0000FFFF)
    for i, off in enumerate(playlist_offsets):
        struct.pack_into("<I", hphs, 0x14 + 4 * i, off)
    out.extend(hphs)
    out.extend(playlist_records)

    return bytes(out)


def validate(db_path: Path, sd_path: Path, mount_path: Path) -> int:
    tracks, playlists = parse_itunesdb(db_path.read_bytes())
    sd_bytes = sd_path.read_bytes()
    rebuilt = build_itunessd(tracks, playlists)

    print(f"iTunesDB tracks:    {len(tracks)}")
    print(f"iTunesDB playlists: {len(playlists)} (non-empty/master)")

    missing = [t.path for t in tracks if not (mount_path / t.path.lstrip("/")).is_file()]
    print(f"Audio files found:  {len(tracks) - len(missing)}/{len(tracks)}")
    if missing:
        print("Missing files:", missing)
        return 1

    orig_sha = hashlib.sha256(sd_bytes).hexdigest()
    built_sha = hashlib.sha256(rebuilt).hexdigest()
    print(f"Original iTunesSD:  {len(sd_bytes)} bytes, sha256={orig_sha}")
    print(f"Rebuilt  iTunesSD:  {len(rebuilt)} bytes, sha256={built_sha}")

    if sd_bytes == rebuilt:
        print("RESULT: EXACT BIT-FOR-BIT MATCH")
        return 0

    for i, (a, b) in enumerate(zip(sd_bytes, rebuilt)):
        if a != b:
            print(f"First mismatch at 0x{i:X}: orig=0x{a:02X}, built=0x{b:02X}")
            break
    return 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--sd", type=Path, default=DEFAULT_SD)
    parser.add_argument("--mount", type=Path, default=DEFAULT_MOUNT)
    parser.add_argument("--output", type=Path, help="Optional output path for rebuilt iTunesSD")
    args = parser.parse_args()

    rc = validate(args.db, args.sd, args.mount)
    if args.output:
        tracks, playlists = parse_itunesdb(args.db.read_bytes())
        args.output.write_bytes(build_itunessd(tracks, playlists))
        print(f"Wrote rebuilt iTunesSD to {args.output}")
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
