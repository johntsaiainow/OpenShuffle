<p align="center"><img src="docs/branding/banner.svg" alt="OpenShuffle — Free the Music. Preserve the Hardware." width="100%"></p>

<p align="center"><strong>Free the Music. Preserve the Hardware.</strong></p>

<p align="center">
  <img alt="Platform: Linux" src="https://img.shields.io/badge/platform-Linux-24485c">
  <img alt="Hardware: iPod Shuffle 3G" src="https://img.shields.io/badge/target-Shuffle_3G-487f86">
  <img alt="Preservation: Read-only" src="https://img.shields.io/badge/preservation-read--only-2b887c">
  <img alt="Research: Reverse Engineering" src="https://img.shields.io/badge/status-research_preview-c49d66">
</p>

<p align="center">
  <a href="docs/roadmap.md">Roadmap</a> ·
  <a href="docs/hardware.md">Hardware</a> ·
  <a href="docs/phase1-storage-and-databases.md">Database Research</a> ·
  <a href="docs/phase1-phase2-report.md">Research Report</a> ·
  <a href="#tools">Tools</a>
</p>

---

Open-source reverse engineering, Linux sync tooling, and firmware/BootROM research for the **Apple iPod Shuffle 3rd Generation** (`VID 0x05ac`, `PID 0x1302`).

## Project Goals

1. **Open-Source Sync & Management**: Reverse-engineer `iTunesSD`, `iTunesDB`, auxiliary control files, `Speakable/` VoiceOver assets, and USB behavior so the Shuffle 3rd Gen can be managed on Linux without iTunes.
2. **Firmware & BootROM Research**: Acquire and analyze the device firmware and BootROM to understand the SoC architecture, update/DFU path, and signature verification.

See [docs/roadmap.md](docs/roadmap.md) for the full phased roadmap.

## Current Progress (Phase 1 Complete; Phase 2 Analysis Complete)

- **Hardware & Read-Only Preservation** ([docs/hardware.md](docs/hardware.md)):
  - Identified Apple iPod Shuffle 3rd Gen (`05ac:1302`, `2,025,842,688` bytes, `2048`-byte logical sectors).
  - Preserved a raw read-only recovery image via `ddrescue` and verified FAT32 superfloppy layout (no MBR partition table / no hidden firmware partition on LUN 0).
  - Mapped the `ddrescue` unread gap (`0x0FF40000`–`0x0FF60000`) exclusively to a user `/MP3/` file; `iPod_Control/` is unaffected.
- **Database & Control File Reverse Engineering** ([docs/phase1-storage-and-databases.md](docs/phase1-storage-and-databases.md)):
  - Parsed all 5 `mhsd` sections of `iTunesDB` (`mhla`, `mhlt`, `mhlp`).
  - Reverse-engineered the Shuffle 3G binary `iTunesSD` format (`bdhs`, `hths`, `rths`, `hphs`, `lphs`) and cross-referenced track/playlist fields against `iTunesDB`.
  - Documented `iTunesPlaylists`, `iTunesPState`, `iTunesPrefs` (`frpd`), `iTunesControl`, and `Speakable/` `.plist`/`.wav` assets.
- **Bit-for-Bit `iTunesSD` Prototype** ([tools/itunessd_sync.py](tools/itunessd_sync.py)):
  - Rebuilds `iTunesSD` directly from `iTunesDB` and validates disk audio paths.
  - Verified exact byte-for-byte (`4,424` bytes, matching SHA-256) reproduction of the device's 11-track `iTunesSD`.
- **Phase 2 USB Reconnaissance & Test Preparation** ([docs/phase1-phase2-report.md](docs/phase1-phase2-report.md)):
  - Captured USB descriptors, SCSI inquiry/VPD, Apple SysInfo, and documented USB re-enumeration/read-only quirks.
  - Verified the preserved image and map checksums; generated a reversible two-track/VoiceOver test payload.
  - Configuration 1→2→1 was tested and restored; SCSI STOP failed, and kernel logs recorded capacity errors plus a failed write during re-enumeration. Check the live device before further I/O; playback/VoiceOver still needs headphone observation.

## Repository Layout

```text
OpenShuffle/
├── docs/       # Hardware notes, Phase 1 database specs, and roadmap
├── tools/      # Python analysis scripts and iTunesSD sync prototype
├── usb/        # Phase 2: USB descriptors and protocol captures
├── firmware/   # Phase 3: Firmware images and analysis
└── rom/        # Phase 3: BootROM dumps and analysis
```

> Local raw disk images (`dumps/*.img`) and mounted device files (`analysis/`) are kept out of version control.

## Tools

Run from the repository root with the preserved image mounted at `analysis/mount/`:

```bash
# Inspect iTunesDB sections, tracks, and playlists
python3 tools/inspect_itunesdb_sections.py
python3 tools/extract_itunesdb_tracks.py

# Inspect Shuffle 3G iTunesSD records
python3 tools/inspect_itunessd.py

# Validate iTunesDB/iTunesSD consistency and verify bit-for-bit iTunesSD rebuild
python3 tools/itunessd_sync.py
```

## Safety

All analysis to date is strictly read-only against a preserved raw disk image. No firmware modification or flashing has been performed.
