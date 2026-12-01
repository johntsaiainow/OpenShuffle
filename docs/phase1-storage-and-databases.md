# Phase 1 Findings: Storage Layout, iTunes Databases & VoiceOver

## 1. Disk Image Layout & Unread Gap Verification

Inspected `dumps/ipod-shuffle-gen3-recovery.img` (`2,025,842,688` bytes) and `dumps/ipod-shuffle-gen3-recovery.map`:

- **Superfloppy FAT32 Volume**: No MBR partition table exists (all 4 partition entries at offsets `446..510` are `0x00`). Sector 0 directly contains the FAT32 BIOS Parameter Block (`OEM-ID "BSD  4.4"`, label `"IPOD       "`, serial `0x487a08fd`):
  - Bytes per sector: `2048`
  - Sectors per cluster: `2` (`4096` bytes/cluster)
  - Reserved sectors: `32` (`fat_offset = 0x10000`)
  - Number of FATs: `2`, sectors/FAT: `965` (`data_offset = 0x3D5000`)
  - Root cluster: `2`
- **No Hidden Firmware Partition**: LUN 0 exposes only this single FAT32 filesystem; firmware is not stored in a separate disk partition on `/dev/sda`.
- **Unread `ddrescue` Gap (`0x0FF40000`–`0x0FF60000`)**:
  - Maps to FAT clusters `64365..64396` (`0xFB6D..0xFB8C`), verified all-zero in the dump image.
  - Walking the FAT chain back (`5851` clusters) lands at start cluster `58514` (`0xE492`), which belongs exclusively to `/MP3/T Harv Eker, Author- Secrets Of The Millionaire Mind.mp3` (`SFN: THARVE~1.MP3`, `39,850,864` bytes).
  - None of `iPod_Control/` (databases, `.m4a` tracks, or `Speakable/` assets) overlap the unreadable region.

---

## 2. `iTunesDB` Baseline (`35,270` bytes)

Parsed by `tools/inspect_itunesdb_sections.py`, `tools/extract_itunesdb_tracks.py`, and `tools/inspect_mhyp_children.py`:

- **Section 0** (`type=4` @ `0xF4`): `mhla` album list with 1 `mhia` entry (`French Music For Harp & Strings`).
- **Section 1** (`type=1` @ `0x2DE`): `mhlt` track list with 11 `mhit` tracks (`header=624`), all `.m4a` AAC files under `iPod_Control/Music/F00..F02`.
- **Section 2** (`type=3` @ `0x3920`) & **Section 3** (`type=2` @ `0x5A42`): `mhlp` playlist lists with 3 `mhyp` entries:
  1. `Lynn’s iPod` (`master=1`, `11` items, `pid=0xF1B308A1F8477AAE`)
  2. `Classical Music` (`master=0`, `11` items, `pid=0xF6AD530645E07EF6`)
  3. `Recently Added` (`master=0`, `0` items, `pid=0x6766EB844839EE19`)
- **Section 4** (`type=5` @ `0x7B64`): Special `mhlp` list with 2 empty playlists (`Audiobooks`, `Music`).

---

## 3. `iTunesSD` Specification (`4,424` bytes)

`iTunesSD` uses the Shuffle 3rd Gen little-endian `bdhs` format (4-byte tags written in reverse byte order relative to `mhbd`/`mhit`/`mhyp`). Verified across all 11 tracks and 2 playlists by `tools/inspect_itunessd.py`:

### `bdhs` File Header (`0x00..0x3F`, 64 bytes)
| Offset | Size | Value / Meaning |
| --- | --- | --- |
| `+0x00` | 4 | Magic `b"bdhs"` |
| `+0x04` | 4 | Version (`0x02000003`) |
| `+0x08` | 4 | Header size (`0x40` = 64) |
| `+0x0C` | 4 | Track count (`11`) |
| `+0x10` | 4 | Playlist count (`2`) |
| `+0x20` | 4 | Track count (`11`) |
| `+0x24` | 4 | Offset to `hths` track table (`0x40`) |
| `+0x28` | 4 | Offset to `hphs` playlist table (`0x107C`) |

### `hths` Track Table Header (`@ 0x40`, 64 bytes)
- `+0x00`: `b"hths"`, `+0x04`: `0x40` (header length), `+0x08`: track count (`11`), `+0x14..`: array of `track_count` 32-bit offsets to `rths` records.

### `rths` Track Record (`372` / `0x174` bytes each)
Cross-referenced field-by-field against `iTunesDB` `mhit` records:
| Offset | Size | Observed Value / `mhit` Match |
| --- | --- | --- |
| `+0x00` | 4 | Magic `b"rths"` |
| `+0x04` | 4 | Record size (`0x174` = 372) |
| `+0x08` | 4 | Start time ms (`0`) |
| `+0x0C` | 4 | Stop time ms (matches `mhit+0x28` track length ms) |
| `+0x14` | 4 | Audio codec/format (`2` for all 11 `.m4a` tracks) |
| `+0x18` | 256 | Null-padded ASCII path (e.g. `/iPod_Control/Music/F01/HCBA.m4a`) |
| `+0x11C` | 4 | Playback/flag (`1`) |
| `+0x120` | 4 | Gapless pregap samples (`2112` = `0x840`, matches `mhit+0xB8`) |
| `+0x124` | 4 | Gapless postgap samples (matches `mhit+0xC8`) |
| `+0x128` | 4 | Gapless sample count (matches `mhit+0xBC`, e.g. `29160096` @ 44.1 kHz) |
| `+0x138` | 4 | Album ID (`488` = `0x1E8`, matches `mhit+0x120`) |
| `+0x13C` | 2 | Track number (`1..11`, matches `mhit+0x2C`) |
| `+0x13E` | 2 | Disc number (`1`, matches `mhit+0x5C`) |
| `+0x148` | 8 | 64-bit persistent track `dbid` (matches `mhit+0x70`) |
| `+0x150` | 4 | Artist ID (`491` = `0x1EB`, matches `mhit+0x1E0`) |

### `hphs` Playlist Table Header (`@ 0x107C`, 28 bytes)
- `+0x00`: `b"hphs"`, `+0x04`: `0x1C` (28), `+0x08`: playlist count (`2`), `+0x0C`: `0x0001FFFF`, `+0x10`: `0x0000FFFF`, `+0x14..`: offsets to `lphs` records (`0x1098`, `0x10F0`).

### `lphs` Playlist Record (`0x58` bytes for 11 tracks = `0x2C` header + `4 * count`)
- `+0x00`: `b"lphs"`, `+0x04`: record size (`88`), `+0x08`: item count (`11`), `+0x0C`: track count (`11`).
- `+0x10`: 64-bit playlist persistent ID (`0` for Master playlist `lphs[0]`; `0xF6AD530645E07EF6` for `Classical Music` in `lphs[1]`).
- `+0x18`: playlist type (`1` = Master, `2` = Standard).
- `+0x2C..`: array of `uint32` 0-based track indices into `hths` (`0..10`). Empty playlists (such as `Recently Added` in `iTunesDB`) are omitted from `iTunesSD`.

---

## 4. Auxiliary Files & `Speakable/` Assets

- **`iTunesControl`** (`786,432` bytes): All `0x00` bytes on this device.
- **`iTunesPlaylists`** (`24` bytes): Three 64-bit integers (`0x22E53E8DA93B3BC7`, `0xA785A868FFD87970`, `0x6AF1E8260326BC53`), identical to `MusicPlaylistIDs` in `iTunesPrefs.plist`.
- **`iTunesPState`** (`36` bytes): Nine 32-bit words (`0x11`, `0`, `0`, `1`, `0`, `0x1412`, `0`, `0x00010001`, `0xEAAC3851`) storing playback resume/state metadata.
- **`iTunesPrefs`** (`1,232` bytes): Binary `frpd` record, byte-for-byte identical to the Base64 `iPodPrefs` key in `iTunesPrefs.plist`; contains locale `en_US` (`+0x106`) and host/owner history strings (`Lynn`, `LYNN-PC`, `jtsai`, `BEDROOM-PC`, `john`, `ADAM`).
- **`Speakable/`**:
  - 20 locale `.plist` files mapping prompt IDs (`bv00..bv04`, `ev00..ev02`, `sv01..sv04`) to UI strings.
  - `Messages/` (`23` `.wav` files) and `System/` (`8` `.wav` files): uncompressed `RIFF WAVE` Microsoft PCM, `16-bit`, mono or stereo, `22050 Hz` (`sn05.wav` is stereo `44100 Hz`).
  - `Playlists/` (FAT cluster `30`) and `Tracks/` (FAT cluster `31`): raw FAT32 inspection confirms both directories contain only `.` and `..` with zero active or deleted (`0xE5`) directory entries.
  - Neither `rths` nor `lphs` in `iTunesSD` stores any VoiceOver file path string; the only persistent per-track/per-playlist identifiers stored in `iTunesSD` are the 64-bit track `dbid` (`rths+0x148`) and 64-bit playlist `pid` (`lphs+0x10`). Exact `Tracks/` and `Playlists/` filename matching and hardware VoiceOver triggers are deferred to Phase 2 on-device testing.

---

## 5. Bit-for-Bit `iTunesSD` Rebuild Verification

`tools/itunessd_sync.py` parses `iTunesDB` (`mhlt` tracks and `mhlp` section 2 playlists), validates all 11 audio file paths on disk, and serializes `iTunesSD` from scratch:

- Original `iTunesSD`: `4,424` bytes, `sha256=afa7696d0db31b5ac8e521bfae5c063177070aa227bb676a0b874b5478410960`
- Rebuilt `iTunesSD`: `4,424` bytes, `sha256=afa7696d0db31b5ac8e521bfae5c063177070aa227bb676a0b874b5478410960` (**exact bit-for-bit match**)
