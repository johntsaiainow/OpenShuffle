# Phase 2 Findings: USB Descriptors & SCSI Reconnaissance

## 1. USB Enumeration Summary

Captured from live device `Bus 003 Device 034` (`/sys/bus/usb/devices/3-1`, artifacts in `usb/`):

- **VID / PID / bcdDevice**: `0x05ac` / `0x1302` / `0.01`
- **Speed**: USB 2.0 High-Speed (`480 Mbps`)
- **Strings**:
  - `iManufacturer (1)`: `Apple Inc.`
  - `iProduct (2)`: `iPod`
  - `iSerial (3)`: `000A27001CDD6BBA`
- **Configurations (`bNumConfigurations = 2`)**:
  - **Configuration 1** (currently active, `bConfigurationValue = 1`):
    - `bmAttributes = 0xc0` (Self-Powered), `MaxPower = 500mA`, `iConfiguration = 0`
    - 1 Interface (`0`): Class `0x08` (Mass Storage), SubClass `0x06` (SCSI), Protocol `0x50` (Bulk-Only), driver `usb-storage`
    - Endpoints: `0x81` Bulk IN (`512` bytes), `0x02` Bulk OUT (`512` bytes)
  - **Configuration 2** (`bConfigurationValue = 2`):
    - `bmAttributes = 0xc0` (Self-Powered), `MaxPower = 100mA`, `iConfiguration = 4` (string unread without usbfs write permission)
    - 1 Interface (`0`): Class `0x08` (Mass Storage), SubClass `0x06` (SCSI), Protocol `0x50` (Bulk-Only)
    - Endpoints: `0x81` Bulk IN (`512` bytes), `0x02` Bulk OUT (`512` bytes)
- **Raw Descriptor Blob**: `usb/usb-3-1-descriptors.bin` (`82` bytes)

> Note: In standard Mass Storage mode (`05ac:1302`), no HID or Audio interface is exposed in either USB configuration.

---

## 2. SCSI Mass Storage Inquiry & Apple VPD SysInfo (`sda` / `sg0`)

Read from `/sys/block/sda/device/inquiry` (`usb/sda-scsi-inquiry.bin`, `36` bytes) and `tools/read_scsi_sysinfo.py`:

- **Standard Inquiry**:
  - Peripheral Device Type: `0x00` (Direct-access block device), Removable (`RMB = 1`)
  - SCSI Level: `2` (`SPC`/`SCSI-2`), Response Data Format `2`, Additional Length `0x33`
  - Vendor: `Apple   `, Model: `iPod            `, Revision: `2.70`
- **VPD `0x00`** (`usb/sg-vpd-00.txt`): Supported pages `0x00`, `0x80`, `0x83`, `0xB0`, `0xC0`–`0xFF`.
- **VPD `0x80`** (`usb/sg-vpd-80.bin`, `35` bytes): Unit Serial Number `4H937CAXALB` (followed by `0x00` and `0xCD` padding).
- **VPD `0x83`** (`usb/sg-vpd-83.bin`, `16` bytes): EUI-64 Identifier `000a27001cdd6bba` (matches `FireWireGUID` and USB `iSerial`).
- **VPD `0xC0` -> `0xC2..0xCF`** (`usb/sysinfo.xml`, `3,341` bytes): Full Apple SysInfo XML plist:
  - **Firmware & Hardware**: `BuildID = 1.1`, `VisibleBuildID = 1.1`, `FireWireVersion = 2.70`, `FamilyID = 132`, `UpdaterFamilyID = 132`, `OEMID = 0`, `OEMV = 16`, `MinITunesVersion = 8.1.0`.
  - **Storage & Database**: `FormatType = PBR`, `VolumeFormat = FAT32`, `ShadowDB = true`, `ShadowDBVersion = 2` (no `Hash72`/`Hash58`/`SQLiteDB` keys present in `sysinfo.xml`).
  - **Speakable / VoiceOver**: `Format = PCM`, `SampleRate = 22050`, `iPodVoices = true`, `UseCategoryFolders = true`, `Messages = /iPod_Control/Speakable/Messages/`, `TRSS = id`, `PLSS = id`.
  - **Firmware Update Flags**: `UpdateMethod = 3`, `ReservedMB = 50`, `FWPartSize = 4096`, `Crumbs = true`, `AutoRebootAfterFirmwareUpdate = true`, `BangFolder = false`.
  - **Supported Audio Codecs**: `MP3` (up to `48 kHz`, `320 kbps`), `WAV` (`48 kHz`, `16-bit`), `AIFF` (`48 kHz`, `16-bit`), `AAC` (LC VBR/PNS, AppleDRM, `48 kHz`), `AppleLossless` (`16/32-bit`, `48 kHz`), `Audible` (Types 2–4, AAC).
  - **Power & Volume**: `MinChargingCurrent = 500`, `MaxVolumeLevel = 32`, `MinVolumeLevel = 4`, `PowerInformation = {WillFlash: true, USB: true, FireWire: false}`.

---

## 3. Observed USB Descriptor Reset Quirk

- Running `lsusb -d 05ac:1302 -v` as root (`usb/lsusb-05ac-1302-sudo.txt`) successfully retrieved `iConfiguration 4` (`"iPod USB Interface"` on Configuration 2, `100mA`) and the `Device Qualifier` descriptor, then triggered a USB disconnect/re-enumeration when querying the unsupported `Debug Descriptor` (`No such device`).
- After any USB re-enumeration, Linux resets `/dev/sda` back to `RO=0`; re-apply `sudo blockdev --setro /dev/sda` when preserving read-only state, and avoid querying `Debug Descriptor` via `lsusb -v` while accessing `/dev/sda`.
