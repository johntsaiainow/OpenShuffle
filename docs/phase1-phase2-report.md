# OpenShuffle Phase 1 and Phase 2 Technical Report

## Executive summary

This report consolidates the preserved-device evidence and reverse-engineering results for the iPod Shuffle 3rd Generation (`05ac:1302`, firmware build `1.1`). Phase 1 storage and database analysis is complete. Phase 2's offline analysis, USB/SCSI capture, and reversible test preparation are complete. The two remaining Phase 2 validation activities require interacting with the physical device and listening to playback/VoiceOver prompts, so they are explicitly recorded as pending rather than inferred from static files.

No firmware or device files have been modified as part of this analysis. The source disk was captured as a raw recovery image and is currently exposed read-only (`/dev/sda`, `RO=1`). The recovery image and map both pass the repository's SHA-256 manifest check.

For the underlying field-by-field evidence, see [Phase 1 storage and database findings](phase1-storage-and-databases.md), [USB and SCSI findings](phase2-usb-and-scsi.md), and [the Phase 2 test plan and detailed capability report](phase2-report.md).

## 1. Scope and evidence

The work covers the FAT32 volume exposed on LUN 0, its `iTunesDB`, `iTunesSD`, auxiliary iTunes files, `Speakable/` assets, USB descriptors, SCSI inquiry/VPD data, and the device's Apple SysInfo plist. Evidence is in `analysis/`, `dumps/`, and `usb/`; parsing and preparation utilities are in `tools/`.

The raw image is `2,025,842,688` bytes with 2,048-byte logical sectors. `sha256sum -c dumps/SHA256SUMS` reports both the recovery image and map as `OK`. The current host still sees the Shuffle as `/dev/sda` with block read-only set. USB userspace enumeration from this execution environment is unavailable (`lsusb` reports `unable to initialize libusb: -99`), so the historical captured descriptor files remain the basis for USB detail here.

## 2. Phase 1: storage and databases

### 2.1 Disk organization and preservation

The volume is a FAT32 superfloppy: the BIOS Parameter Block begins in sector 0, and all four MBR partition entries are zero. The filesystem reports 2,048-byte sectors, two sectors per cluster (4,096-byte clusters), 32 reserved sectors, two FATs, 965 sectors per FAT, and root cluster 2. No separate firmware partition is exposed on the user-visible LUN 0.

The `ddrescue` map records an unread range at `0x0FF40000`–`0x0FF60000` (`0x20000` bytes). Those bytes are zero-filled in the recovery image. FAT-chain analysis places the affected clusters solely within `/MP3/T Harv Eker, Author- Secrets Of The Millionaire Mind.mp3`; the unread gap does not overlap `iPod_Control/` databases, music, or VoiceOver assets.

### 2.2 `iTunesDB`

The 35,270-byte database contains five `mhsd` sections. The parsed library has one album entry and 11 `mhit` AAC tracks under `iPod_Control/Music/F00..F02`. Playlist sections describe the master playlist (`Lynn’s iPod`, 11 items), `Classical Music` (11 items), `Recently Added` (empty), and a special section with empty `Audiobooks` and `Music` playlists. Persistent playlist IDs and track database IDs are recorded in the detailed Phase 1 document.

### 2.3 `iTunesSD` format and consistency

The device's 4,424-byte `iTunesSD` uses little-endian `bdhs`/`hths`/`rths` track records and `hphs`/`lphs` playlist records. It contains 11 fixed-size `0x174`-byte track records and two playlist entries. Parsed track paths, timing, codec, gapless metadata, album/artist IDs, track/disc numbers, and persistent `dbid` values were cross-referenced with corresponding `iTunesDB` fields. Playlist item arrays contain zero-based indices into the track table; the empty `Recently Added` list is absent from `iTunesSD`.

`tools/itunessd_sync.py` rebuilds this file from `iTunesDB`, checks that all referenced audio files exist, and reproduces the preserved file exactly: both original and rebuilt output are 4,424 bytes with SHA-256 `afa7696d0db31b5ac8e521bfae5c063177070aa227bb676a0b874b5478410960`.

### 2.4 Auxiliary state and VoiceOver assets

`iTunesControl` is 786,432 zero bytes in the preserved image. `iTunesPlaylists` contains three 64-bit playlist identifiers matching the `MusicPlaylistIDs` in `iTunesPrefs.plist`. `iTunesPState` is a 36-byte playback-state record. The 1,232-byte binary `iTunesPrefs` record matches the plist's Base64 `iPodPrefs` payload and includes locale and host/owner history strings.

`Speakable/` contains localized prompt plists plus PCM WAV messages and system prompts (normally 22,050 Hz, 16-bit; one noted system prompt is stereo 44,100 Hz). On the preserved filesystem, `Speakable/Tracks/` and `Speakable/Playlists/` have no active or deleted entries. SysInfo says VoiceOver uses PCM, category folders, and ID-based `TRSS`/`PLSS`. The on-device naming convention and trigger behavior remain a hardware-validation question.

## 3. Phase 2: USB, SCSI, and device capabilities

### 3.1 USB interface

Captured descriptors identify Apple `05ac:1302`, USB 2.0 High-Speed, with two configurations. Both expose one USB Mass Storage / SCSI / Bulk-Only interface using bulk endpoints `0x81` IN and `0x02` OUT (512-byte packets). Configuration 1 advertises 500 mA. Configuration 2 advertises 100 mA and has configuration string index 4, resolved in the privileged capture as `iPod USB Interface`. No HID or USB audio interface is exposed in these configurations.

### 3.2 SCSI and Apple SysInfo

Standard SCSI inquiry identifies a removable direct-access Apple iPod, revision `2.70`. Supported VPD pages include `0x80` (unit serial), `0x83` (EUI-64), and Apple vendor pages `0xC0`–`0xFF`. The EUI-64 `000a27001cdd6bba` matches the USB serial / FireWire GUID. The assembled `usb/sysinfo.xml` reports BuildID and VisibleBuildID `1.1`, FamilyID and UpdaterFamilyID `132`, ShadowDB version 2, FAT32/PBR storage, and no `SQLiteDB` or `Hash58`/`Hash72` entries.

SysInfo also reports Speakable PCM at 22,050 Hz, category folders, and `TRSS=id` / `PLSS=id`. Firmware update metadata includes UpdateMethod 3, 50 reserved MB, 4096-byte firmware partition sizing, crumbs enabled, and automatic reboot after update. These values describe reported device capabilities; they do not establish a way to extract firmware or bypass its signature checks.

### 3.3 Host and device behavior already observed

The captured privileged `lsusb -v` query resolved the second configuration's string but querying an unsupported Debug Descriptor caused disconnect/re-enumeration. The kernel also resets `/dev/sda` to writable after USB re-enumeration, so read-only protection must be checked and re-applied after reconnect. These observations are documented in `docs/phase2-usb-and-scsi.md`.

The scripted probe `tools/probe_usb_modes.py` can request configuration 1→2→1 and issue SCSI STOP UNIT, logging snapshots and kernel messages. It has not been run in this session; no claims are made about the results of those operations. Physical Off / Play in Order / Shuffle switch states and control-button transitions have not been recorded.

## 4. Reversible on-device test preparation

`tools/prepare_sync_test.py` has generated a staged test tree under `analysis/test_sync/`. It contains two short AAC tones (440 Hz and 880 Hz), a rebuilt `iTunesSD` that places them first in the master list and adds a two-track test playlist, and VoiceOver prompt files that test uppercase versus lowercase hexadecimal ID filenames. The original `iTunesSD` is saved as `analysis/test_sync/iTunesSD.orig` for rollback. The staged tree is separate from the preserved source image.

The test is designed to leave `iTunesDB` and `iTunesControl` untouched and to test playback plus track/playlist VoiceOver naming. The preparation artifact is not a hardware result: files have not been copied to the live device and there is no reported headphone observation. Therefore firmware checksum/signature enforcement, the minimum required on-device file set, and accepted VoiceOver filename casing are still unknown.

## 5. Completion status and outstanding validation

| Work item | Status | Evidence / next action |
| --- | --- | --- |
| Phase 1 preservation, layout, database parsing, and offline rebuild | Complete | Findings in `phase1-storage-and-databases.md`; recovery image checksums verified. |
| Phase 2 USB descriptors, SCSI inquiry/VPD, SysInfo analysis | Complete | Captures in `usb/`; analysis in `phase2-usb-and-scsi.md`. |
| Phase 2 reversible sync/VoiceOver test payload | Prepared | `analysis/test_sync/`; deploy only during a controlled live-device session, then capture playback and prompt observations and restore original `iTunesSD`. |
| Config switching, STOP/eject, physical switch/button/remote/charging behavior | Pending | Run `tools/probe_usb_modes.py` against the connected device and document each physical state; verify read-only state after any reconnect. |
| Checksum/signature enforcement and minimum required files | Pending | Requires controlled on-device test and observation; current `sysinfo.xml` absence of hash keys is not proof of absent validation. |
| Speakable track/playlist ID filename casing and VoiceOver triggers | Pending | Deploy prepared A/B files and record which prompts are actually spoken on hardware. |
| Firmware and BootROM acquisition / analysis | Phase 3 | Not part of this report's Phase 1/2 work. |

Phase 2 is complete as an offline reconnaissance and preparation milestone. The hardware behavior experiments remain open until device-side evidence is collected; marking them complete now would overstate the evidence.

## 6. Safety and reproducibility notes

- Keep the preserved image and map as the recovery baseline; both passed the recorded SHA-256 manifest check in this workspace.
- Do not query the known problematic Debug Descriptor while the device is in use.
- Re-check `lsblk -o NAME,RO` and restore block-level read-only state after any USB re-enumeration.
- If running the staged sync test, preserve the original `iTunesSD`, use the rollback procedure in `phase2-report.md`, cleanly unmount, and record physical playback and VoiceOver observations separately from the offline preparation result.
- No firmware flashing, firmware modification, or BootROM extraction was performed.
