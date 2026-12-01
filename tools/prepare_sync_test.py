#!/usr/bin/env python3
"""Prepare a minimal, reversible Phase 2 on-device sync + VoiceOver test payload."""

from __future__ import annotations

import argparse
import hashlib
import shutil
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import itunessd_sync as sd_mod

DEFAULT_DB = Path("analysis/mount/iPod_Control/iTunes/iTunesDB")
DEFAULT_SD = Path("analysis/mount/iPod_Control/iTunes/iTunesSD")
DEFAULT_SPEAKABLE = Path("analysis/mount/iPod_Control/Speakable")
DEFAULT_OUT = Path("analysis/test_sync")

TEST_A_DBID = 0xAABBCCDDEEFF0001
TEST_B_DBID = 0xAABBCCDDEEFF0002
TEST_PL_PID = 0xAABBCCDDEEFF1001


def generate_m4a_tone(out_path: Path, freq_hz: int, duration_s: int = 3) -> int:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        f"sine=frequency={freq_hz}:sample_rate=44100:duration={duration_s}",
        "-ac",
        "2",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    subprocess.run(cmd, check=True, capture_output=True)
    return duration_s * 1000


def prepare_payload(db_path: Path, sd_path: Path, speakable_dir: Path, out_dir: Path) -> None:
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)

    # Keep untouched copy of original iTunesSD for one-command rollback
    orig_sd_bytes = sd_path.read_bytes()
    (out_dir / "iTunesSD.orig").write_bytes(orig_sd_bytes)

    tracks, playlists = sd_mod.parse_itunesdb(db_path.read_bytes())

    music_f00 = out_dir / "iPod_Control/Music/F00"
    dur_a_ms = generate_m4a_tone(music_f00 / "TSTA.m4a", 440, 3)
    dur_b_ms = generate_m4a_tone(music_f00 / "TSTB.m4a", 880, 3)

    idx_a = len(tracks)
    tracks.append(
        sd_mod.TrackEntry(
            track_id=9001,
            dbid=TEST_A_DBID,
            path="/iPod_Control/Music/F00/TSTA.m4a",
            codec_type=2,
            start_ms=0,
            stop_ms=dur_a_ms,
            pregap=2112,
            postgap=0,
            sample_count=44100 * 3,
            album_id=488,
            artist_id=491,
            track_num=1,
            disc_num=1,
        )
    )
    idx_b = len(tracks)
    tracks.append(
        sd_mod.TrackEntry(
            track_id=9002,
            dbid=TEST_B_DBID,
            path="/iPod_Control/Music/F00/TSTB.m4a",
            codec_type=2,
            start_ms=0,
            stop_ms=dur_b_ms,
            pregap=2112,
            postgap=0,
            sample_count=44100 * 3,
            album_id=488,
            artist_id=491,
            track_num=2,
            disc_num=1,
        )
    )

    # Update Master playlist (index 0) to include test tracks at the front so they play immediately
    master = playlists[0]
    playlists[0] = sd_mod.PlaylistEntry(
        title=master.title,
        pid=0,
        is_master=True,
        track_indices=(idx_a, idx_b) + master.track_indices,
    )

    # Add dedicated test playlist
    playlists.append(
        sd_mod.PlaylistEntry(
            title="OpenShuffle Test",
            pid=TEST_PL_PID,
            is_master=False,
            track_indices=(idx_a, idx_b),
        )
    )

    new_sd = sd_mod.build_itunessd(tracks, playlists)
    itunes_out = out_dir / "iPod_Control/iTunes"
    itunes_out.mkdir(parents=True)
    (itunes_out / "iTunesSD").write_bytes(new_sd)

    # VoiceOver A/B casing test using verified 22050 Hz PCM WAV prompts from device
    tracks_vo = out_dir / "iPod_Control/Speakable/Tracks"
    pl_vo = out_dir / "iPod_Control/Speakable/Playlists"
    tracks_vo.mkdir(parents=True)
    pl_vo.mkdir(parents=True)

    # Track A: uppercase hex dbid ("Battery Full")
    shutil.copy2(speakable_dir / "Messages/bv00.wav", tracks_vo / f"{TEST_A_DBID:016X}.wav")
    # Track B: lowercase hex dbid ("Battery 75%")
    shutil.copy2(speakable_dir / "Messages/bv01.wav", tracks_vo / f"{TEST_B_DBID:016x}.wav")
    # Playlist: uppercase hex pid ("Playlist")
    shutil.copy2(speakable_dir / "Messages/sv02.wav", pl_vo / f"{TEST_PL_PID:016X}.wav")

    sha_new = hashlib.sha256(new_sd).hexdigest()
    print(f"Prepared test sync payload in {out_dir}")
    print(f"  Original iTunesSD: {len(orig_sd_bytes)} bytes")
    print(f"  Test     iTunesSD: {len(new_sd)} bytes (sha256={sha_new})")
    print(f"  Test Track A (440 Hz): /iPod_Control/Music/F00/TSTA.m4a dbid=0x{TEST_A_DBID:016X} -> {TEST_A_DBID:016X}.wav")
    print(f"  Test Track B (880 Hz): /iPod_Control/Music/F00/TSTB.m4a dbid=0x{TEST_B_DBID:016X} -> {TEST_B_DBID:016x}.wav")
    print(f"  Test Playlist:         pid=0x{TEST_PL_PID:016X} -> {TEST_PL_PID:016X}.wav")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--sd", type=Path, default=DEFAULT_SD)
    parser.add_argument("--speakable", type=Path, default=DEFAULT_SPEAKABLE)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    prepare_payload(args.db, args.sd, args.speakable, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
