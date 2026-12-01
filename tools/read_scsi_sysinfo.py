#!/usr/bin/env python3
"""Read Apple iPod SysInfo XML and identity VPD pages via read-only SCSI Inquiry."""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

DEFAULT_DEVICE = "/dev/sda"
DEFAULT_OUT_DIR = Path("usb")


def query_vpd_raw(device: str, page: int) -> bytes:
    cmd = ["sg_inq", "--raw", "--vpd", f"--page=0x{page:02x}", device]
    res = subprocess.run(cmd, check=True, capture_output=True)
    return res.stdout


def extract_vpd_payload(raw: bytes) -> bytes:
    if len(raw) < 4:
        raise ValueError(f"Short VPD response: {len(raw)} bytes")
    length = (raw[2] << 8) | raw[3]
    return raw[4:4 + length]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", default=DEFAULT_DEVICE)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)

    for page in (0x80, 0x83):
        raw = query_vpd_raw(args.device, page)
        (args.out_dir / f"sg-vpd-{page:02x}.bin").write_bytes(raw)
        print(f"VPD 0x{page:02x}: {len(raw)} bytes")

    c0_payload = extract_vpd_payload(query_vpd_raw(args.device, 0xC0))
    pages = list(c0_payload)
    print("Apple VPD 0xC0 subpages:", [f"0x{p:02x}" for p in pages])

    xml_chunks: list[bytes] = []
    for page in pages:
        raw = query_vpd_raw(args.device, page)
        payload = extract_vpd_payload(raw)
        xml_chunks.append(payload)

    sysinfo_bytes = b"".join(xml_chunks)
    out_xml = args.out_dir / "sysinfo.xml"
    out_xml.write_bytes(sysinfo_bytes)
    print(f"Wrote {out_xml} ({len(sysinfo_bytes)} bytes)\n")
    print(sysinfo_bytes.decode("utf-8", errors="replace"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
