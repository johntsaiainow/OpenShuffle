# OpenShuffle Project Roadmap & Goals

## Vision & Scope

**OpenShuffle** targets the **Apple iPod Shuffle 3rd Generation** (`VID 0x05ac`, `PID 0x1302`) with a two-track objective:

1. **Open-Source Sync & Management**: Fully reverse-engineer the on-device databases (`iTunesSD`, `iTunesDB`, VoiceOver `Speakable/` assets, and auxiliary control files) and USB behavior so the device can be synced, managed, and updated with VoiceOver on Linux without iTunes.
2. **Firmware & BootROM Reverse Engineering**: Identify, acquire, and reverse-engineer the device firmware and BootROM to understand the SoC architecture, boot/update path, and signature/verification mechanisms, evaluating custom firmware feasibility.

---

## Current Baseline (Observed)

### 1. Hardware & Storage Image
- **Device**: Apple iPod Shuffle 3rd Gen (`05ac:1302`), block device `/dev/sda` (`RO=1`), capacity `2,025,842,688` bytes (`2048`-byte logical sectors).
- **Recovery Dump**: `dumps/ipod-shuffle-gen3-recovery.img` + `dumps/ipod-shuffle-gen3-recovery.map` + `dumps/SHA256SUMS`.
  - Unread/bad range in mapfile: `0x0FF40000`–`0x0FF60000` (`0x20000` bytes); verified all-zero in the dump image.
- **Partition Layout**: Superfloppy FAT32 volume starting directly at sector 0 (`OEM-ID "BSD  4.4"`, label `"IPOD       "`, volume serial `0x487a08fd`). All 4 MBR partition table entries are zero—no hidden raw firmware partition is exposed on LUN 0.

### 2. Filesystem & Control Files (`analysis/mount/`)
- `MP3/`: User-placed loose audio files (`.mp3`, `.wav`, `.mid`) outside `iTunesDB`/`iTunesSD`.
- `iPod_Control/Music/F00..F02`: 11 `.m4a` tracks.
- `iPod_Control/Speakable/`: 20+ locale `.plist` files plus PCM `.wav` assets (`22050 Hz`, 16-bit stereo) under `Messages/` and `System/`; `Playlists/` and `Tracks/` currently empty.
- `iPod_Control/iTunes/`:
  - `iTunesDB` (`35,270` bytes): Parsed across all 5 `mhsd` sections (`mhla`, `mhlt` with 11 `mhit` tracks, `mhlp` playlists) by `tools/*.py`.
  - `iTunesSD` (`4,424` bytes): Shuffle 3G binary database (`bdhs` header, `hths` track table with 11 `0x174`-byte `rths` entries, `hphs` playlist table with 2 `lphs` entries).
  - `iTunesControl` (`786,432` bytes): Currently all zeros.
  - `iTunesPlaylists` (`24` bytes), `iTunesPState` (`36` bytes), `iTunesPrefs` (`1,232` bytes, `frpd` header), `iTunesPrefs.plist` (`2,867` bytes, `iTunesVersion` `12.6.2`).

---

## Phased Goals

### Phase 1 — Storage, Database & VoiceOver Reverse Engineering (Read-Only / Offline)
- [x] Preserve raw image safely and verify read-only mounting (`docs/hardware.md`).
- [x] Parse `iTunesDB` sections, tracks, and playlists (`tools/*.py`).
- [x] Document `iTunesDB` layout and findings in `docs/phase1-storage-and-databases.md`.
- [x] Complete `iTunesSD` specification (`bdhs`, `hths`, `rths`, `hphs`, `lphs` field-by-field mapping against `iTunesDB` and audio files) via `tools/inspect_itunessd.py`.
- [x] Reverse-engineer `iTunesPlaylists`, `iTunesPState`, `iTunesPrefs`, and `iTunesControl` baseline roles (`docs/phase1-storage-and-databases.md`).
- [x] Determine which file or free space overlaps `0x0FF40000`–`0x0FF60000` in the recovery image (`/MP3/T Harv Eker, Author- Secrets Of The Millionaire Mind.mp3`, no `iPod_Control/` impact).
- [x] Map `Speakable/` baseline (`Messages/` + `System/` PCM `.wav` parameters, `Playlists/`/`Tracks/` raw FAT32 state, and `dbid`/`pid` linkage in `iTunesSD`); on-device `Tracks/`/`Playlists/` trigger validation moves to Phase 2.
- [x] Build a clean offline `iTunesSD` + `iTunesDB` validator/builder prototype (`tools/itunessd_sync.py`, verified bit-for-bit against the 11-track `iTunesSD`).

### Phase 2 — USB Protocol & On-Device Sync Validation (Offline Reconnaissance Complete)
- [x] Capture initial USB descriptors (`lsusb -v`, sysfs raw `82`-byte blob), `iConfiguration 4` (`"iPod USB Interface"`), topology, udev metadata, and SCSI Inquiry (`rev 2.70`) into `usb/` (`docs/phase2-usb-and-scsi.md`).
- [x] Capture Apple SCSI VPD pages (`0x80`, `0x83`, `0xC0` -> `0xC2..0xCF`) into `usb/sysinfo.xml` via `tools/read_scsi_sysinfo.py` (`BuildID=1.1`, `FamilyID=132`, `ShadowDB=true` v2, `Speakable TRSS/PLSS=id`, `UpdateMethod=3`).
- [ ] Document control-button / headphone-remote / charging / DFU or recovery mode transitions over USB (physical-state observations still needed).
- [ ] Test minimal modifications on hardware (after full backup verification) to determine:
  - Whether firmware enforces any checksum, signature, or hash over `iTunesSD`, `iTunesDB`, or `iTunesControl`.
  - Minimum required files/fields for track playback, playlists, and VoiceOver announcements (`Speakable/Tracks/` & `Playlists/` exact filename format).

Phase 2 USB/SCSI capture, capability analysis, and reversible sync-test preparation are complete. The device-side experiments above remain open pending live playback/VoiceOver observations; see [the consolidated Phase 1 and Phase 2 report](phase1-phase2-report.md).

### Phase 3 — Firmware & BootROM Acquisition and Reverse Engineering
- [ ] Acquire official Shuffle 3G firmware binary (from official updater/IPSW or device-side extraction) into `firmware/`.
- [ ] Investigate DFU / recovery / diagnostic / USB vendor commands for BootROM or flash dump capability (`rom/`).
- [ ] Identify SoC/CPU architecture, memory map, firmware container format, and cryptographic/signature checks.
- [ ] Evaluate custom code execution / unsigned firmware feasibility.
