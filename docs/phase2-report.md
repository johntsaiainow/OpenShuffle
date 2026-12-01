# Phase 2 Technical Report: USB Protocol, SysInfo & On-Device Sync Plan

## 1. Executive Summary

Phase 2 hardware reconnaissance against the live **Apple iPod Shuffle 3rd Generation** (`VID 0x05ac`, `PID 0x1302`, serial `4H937CAXALB`, `FireWireGUID 000a27001cdd6bba`) established the exact firmware identity, storage/database flags, VoiceOver contract, and update parameters without modifying any bytes on the device:

- **Firmware / Hardware Identity**: `BuildID = 1.1`, `VisibleBuildID = 1.1`, `FireWireVersion = 2.70` (matching SCSI Inquiry `rev 2.70`), `FamilyID = 132`, `UpdaterFamilyID = 132`, `OEMID = 0`, `OEMV = 16`.
- **Database Contract**: `ShadowDB = true`, `ShadowDBVersion = 2` (`iTunesSD` `bdhs` format). `sysinfo.xml` exposes no `SQLiteDB`, `Hash58`, `Hash72`, or `HashAB` keys.
- **VoiceOver Contract (`Speakable`)**: `Format = PCM`, `SampleRate = 22050`, `UseCategoryFolders = true`, `TRSS = id`, `PLSS = id`.
- **Firmware Update Contract**: `FormatType = PBR`, `VolumeFormat = FAT32`, `UpdateMethod = 3`, `ReservedMB = 50`, `FWPartSize = 4096`, `Crumbs = true`, `AutoRebootAfterFirmwareUpdate = true`.
- **Gapless Source**: `ffprobe` on `iPod_Control/Music/F00/PLZA.m4a` confirms `TAG:iTunSMPB = 00000000 00000840 000000BC 00000000007DFF04` (`pregap = 2112`, `postgap = 188`, `sample_count = 8257284`), matching the values in both `iTunesDB` (`mhit`) and `iTunesSD` (`rths`).

---

## 2. USB & SCSI Reconnaissance Log

| Artifact | Source / Method | Key Observations |
| --- | --- | --- |
| `usb/usb-3-1-descriptors.bin` | `/sys/bus/usb/devices/3-1/descriptors` | `82` bytes; `bNumConfigurations = 2`; Config 1 (`500mA`), Config 2 (`100mA`, `iConfiguration = 4`); both expose 1x MSC SCSI Bulk-Only (`08/06/50`) interface with `EP 0x81 IN` & `EP 0x02 OUT` (`512` bytes). |
| `usb/lsusb-05ac-1302-sudo.txt` | `sudo lsusb -d 05ac:1302 -v` | Resolved `iConfiguration 4 = "iPod USB Interface"` and `Device Qualifier` descriptor. Querying unsupported `Debug Descriptor` triggered a USB disconnect (`devnum 36 -> 37`) after ~5s. |
| `usb/sda-scsi-inquiry.bin` | `/sys/block/sda/device/inquiry` | `36` bytes; Direct-Access removable (`RMB=1`), SCSI-2, `Apple   ` / `iPod            ` / `2.70`. |
| `usb/sg-vpd-00.txt` | `sudo sg_inq --vpd --page=0x00 /dev/sda` | Supported VPD pages: `0x00`, `0x80`, `0x83`, `0xB0`, `0xC0`–`0xFF`. |
| `usb/sg-vpd-80.bin` | `tools/read_scsi_sysinfo.py` | `35` bytes; serial `4H937CAXALB\x00` + `0xCD` padding. |
| `usb/sg-vpd-83.bin` | `tools/read_scsi_sysinfo.py` | `16` bytes; EUI-64 `000a27001cdd6bba`. |
| `usb/sysinfo.xml` | `tools/read_scsi_sysinfo.py` (`0xC0` -> `0xC2..0xCF`) | `3,341` bytes XML plist; full device capability manifest. |

### Safety Quirk Documented
- Re-enumeration resets `/dev/sda` kernel block read-only state (`RO=1` -> `RO=0`). Always verify `lsblk -o NAME,RO /dev/sda` and re-apply `sudo blockdev --setro /dev/sda` after any USB disconnect/reconnect when preserving read-only state.
- Avoid `lsusb -v` while accessing `/dev/sda` because querying `Debug Descriptor` resets the Shuffle 3G USB stack.

---

## 3. Option 2 Test Plan: USB Configuration Switching & Eject Behavior

Implemented in `tools/probe_usb_modes.py` (writes timestamped log to `usb/phase2-mode-probe.log`):

### Objectives
1. Observe host and device behavior when switching `bConfigurationValue` from `1` (`500mA`) to `2` (`100mA`, `"iPod USB Interface"`) and back to `1`.
2. Observe whether SCSI `START STOP UNIT` (`sg_start --stop /dev/sda` / `eject`) switches the device into charging/playback mode, disconnects USB, or changes PID/interfaces.
3. Observe USB enumeration under physical switch states (`Off` / `Play in Order` / `Shuffle`) and button combinations (DFU/Recovery discovery for Phase 3).

### Execution Command (Privileged)
```bash
sudo python3 tools/probe_usb_modes.py --switch-config --eject
```

---

## 4. Option 1 Test Plan: Minimal On-Device `iTunesSD` + VoiceOver Validation

Implemented in `tools/prepare_sync_test.py` (staged in `analysis/test_sync/`, verified parseable by `tools/inspect_itunessd.py`):

### Experimental Matrix
| Hypothesis | Test Mechanism | Expected Signal on Hardware |
| --- | --- | --- |
| **H1**: Firmware plays custom `iTunesSD` without touching `iTunesDB` or `iTunesControl` (no hidden signature check) | Write `analysis/test_sync/iPod_Control/iTunes/iTunesSD` (`5,240` bytes, `sha256=40bcd7f5...`) while leaving `iTunesDB` and `iTunesControl` (`0x00`) untouched. | Track A (`440 Hz` chime, 3s) and Track B (`880 Hz` chime, 3s) play before the 11 existing tracks. |
| **H2**: `Speakable/Tracks/` (`TRSS=id`) & `Speakable/Playlists/` (`PLSS=id`) filename casing | Track A (`dbid=0xAABBCCDDEEFF0001`) paired with **uppercase** `AABBCCDDEEFF0001.wav` (`bv00.wav` = *"Battery Full"*); Track B (`dbid=0xAABBCCDDEEFF0002`) paired with **lowercase** `aabbccddeeff0002.wav` (`bv01.wav` = *"Battery 75%"*); Test Playlist (`pid=0xAABBCCDDEEFF1001`) paired with `AABBCCDDEEFF1001.wav` (`sv02.wav` = *"Playlist"*). | Hearing *"Battery Full"* vs *"Battery 75%"* when holding VoiceOver / switching playlists identifies exact filename casing accepted by firmware `1.1`. |

### Deployment & Rollback Procedure (After Option 2 Probe)
```bash
# 1. Mount live device read-write (backup already preserved in dumps/ipod-shuffle-gen3-recovery.img)
sudo blockdev --setrw /dev/sda
sudo mkdir -p /mnt/ipod_test
sudo mount /dev/sda /mnt/ipod_test

# 2. Deploy staged test tracks, iTunesSD, and Speakable A/B files (iTunesDB/iTunesControl untouched)
sudo cp -v analysis/test_sync/iPod_Control/Music/F00/TST*.m4a /mnt/ipod_test/iPod_Control/Music/F00/
sudo cp -v analysis/test_sync/iPod_Control/Speakable/Tracks/*.wav /mnt/ipod_test/iPod_Control/Speakable/Tracks/
sudo cp -v analysis/test_sync/iPod_Control/Speakable/Playlists/*.wav /mnt/ipod_test/iPod_Control/Speakable/Playlists/
sudo cp -v analysis/test_sync/iPod_Control/iTunes/iTunesSD /mnt/ipod_test/iPod_Control/iTunes/iTunesSD

# 3. Clean unmount & eject to test with Apple inline-remote headphones
sudo sync
sudo umount /mnt/ipod_test
sudo eject /dev/sda
```

**Rollback to Original State**:
```bash
sudo blockdev --setrw /dev/sda
sudo mount /dev/sda /mnt/ipod_test
sudo cp -v analysis/test_sync/iTunesSD.orig /mnt/ipod_test/iPod_Control/iTunes/iTunesSD
sudo rm -f /mnt/ipod_test/iPod_Control/Music/F00/TST*.m4a \
           /mnt/ipod_test/iPod_Control/Speakable/Tracks/AABBCCDDEEFF0001.wav \
           /mnt/ipod_test/iPod_Control/Speakable/Tracks/aabbccddeeff0002.wav \
           /mnt/ipod_test/iPod_Control/Speakable/Playlists/AABBCCDDEEFF1001.wav
sudo sync && sudo umount /mnt/ipod_test && sudo blockdev --setro /dev/sda
```

---

## 5. Hardware Execution Results

- [x] **SysInfo capture**: `tools/read_scsi_sysinfo.py` successfully queried VPD `0x80` (35 bytes), `0x83` (16 bytes), and Apple VPD subpages `0xC2`–`0xCF`, and wrote the 3,341-byte `usb/sysinfo.xml`.
- [x] **USB configuration switch**: On 2026-12-01, configuration 1→2→1 succeeded. Configuration 2 remained enumerated as `05ac:1302`, advertised `100mA`, and exposed the string `iPod USB Interface`; configuration 1 was restored with `500mA` advertised.
- [x] **SCSI STOP attempt / post-switch observation**: `sg_start --stop /dev/sda` failed with return code 52 (`No such file or directory`). The device continued to enumerate at configuration 1 during the following five-second observation, but the kernel logged capacity-read failures and a zero-byte block device after re-enumeration.
- [x] **Safety event recorded**: The kernel log also reported the FAT volume had not been properly unmounted and logged an offline write error at sector 4 with a lost asynchronous page write during the configuration switch. This is an observed failed host write; whether any data reached the device is unknown. Do not run the on-device sync payload until the block device's capacity, mount state, filesystem health, and read-only state have been checked.
- [x] **Post-probe state check**: Follow-up showed `/dev/sda` unmounted, at 1.9G, and block read-only enabled (`RO=1`). This confirms normal capacity and a safe current access mode, but it does not prove filesystem integrity or rule out an effect from the logged write error.
- [x] **Read-only filesystem comparison**: `fsck.vfat -n` on the preserved image showed the boot-sector/backup difference, invalid short name/volume label, and dirty bit were already present in the baseline. A read-only path comparison found one additional live file, `iPod_Control/iTunes/iTunesStats` (360 bytes, one cluster; SHA-256 `a3ab8b4378016b81d45f6561f01a2501b1a50458b55858bc6a5e7a8fba68cecb`). The live free-cluster summary remains inconsistent (0 reported vs 332,487 counted free clusters); no repair was attempted.
- [ ] **Option 1 (`test_sync` playback + VoiceOver A/B)**: Awaiting physical headphone playback & VoiceOver observation.

Full probe output is preserved in `usb/phase2-mode-probe.log`. The configuration-switch behavior is now documented, but STOP/eject did not succeed and playback/VoiceOver validation remains pending.
