#!/usr/bin/env python3
"""Phase 2 Option 2 probe: inspect USB configuration switching and eject behavior."""

from __future__ import annotations

import argparse
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_USB_PATH = Path("/sys/bus/usb/devices")
DEFAULT_LOG = Path("usb/phase2-mode-probe.log")


def find_ipod_sysfs(usb_root: Path = DEFAULT_USB_PATH) -> Path | None:
    for dev in sorted(usb_root.iterdir()):
        vid = dev / "idVendor"
        pid = dev / "idProduct"
        if vid.is_file() and pid.is_file():
            if vid.read_text().strip() == "05ac" and pid.read_text().strip() == "1302":
                return dev
    return None


def read_sysfs_snapshot(dev: Path) -> dict[str, str]:
    fields = (
        "busnum",
        "devnum",
        "idVendor",
        "idProduct",
        "bcdDevice",
        "speed",
        "bConfigurationValue",
        "bMaxPower",
        "configuration",
        "bNumInterfaces",
    )
    snap: dict[str, str] = {}
    for name in fields:
        p = dev / name
        if p.is_file():
            try:
                snap[name] = p.read_text().strip()
            except OSError as exc:
                snap[name] = f"<err: {exc}>"
    return snap


def log_line(lines: list[str], msg: str) -> None:
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    line = f"[{ts}] {msg}"
    print(line)
    lines.append(line)


def run_cmd(cmd: list[str]) -> str:
    res = subprocess.run(cmd, capture_output=True, text=True)
    out = (res.stdout + res.stderr).strip()
    return f"rc={res.returncode}: {out}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--switch-config", action="store_true", help="Switch bConfigurationValue 1 -> 2 -> 1")
    parser.add_argument("--eject", action="store_true", help="Test sg_start --stop on /dev/sda")
    parser.add_argument("--device", default="/dev/sda")
    parser.add_argument("--log", type=Path, default=DEFAULT_LOG)
    args = parser.parse_args()

    lines: list[str] = []
    dev = find_ipod_sysfs()
    if dev is None:
        log_line(lines, "ERROR: Apple iPod Shuffle 3G (05ac:1302) not found in /sys/bus/usb/devices")
        args.log.write_text("\n".join(lines) + "\n")
        return 1

    log_line(lines, f"Found sysfs USB device: {dev}")
    log_line(lines, f"Initial snapshot: {read_sysfs_snapshot(dev)}")
    log_line(lines, f"lsusb -d 05ac: -> {run_cmd(['lsusb', '-d', '05ac:'])}")

    if args.switch_config:
        cfg_file = dev / "bConfigurationValue"
        orig_cfg = cfg_file.read_text().strip()
        log_line(lines, f"Switching bConfigurationValue from {orig_cfg} -> 2")
        try:
            cfg_file.write_text("2\n")
            time.sleep(2.0)
            log_line(lines, f"Snapshot in config 2: {read_sysfs_snapshot(dev)}")
            log_line(lines, f"lsusb after config 2: {run_cmd(['lsusb', '-d', '05ac:'])}")
        except OSError as exc:
            log_line(lines, f"Config 2 switch failed: {exc}")
        finally:
            dev_after = find_ipod_sysfs()
            if dev_after is not None:
                try:
                    (dev_after / "bConfigurationValue").write_text(f"{orig_cfg}\n")
                    time.sleep(1.5)
                    log_line(lines, f"Restored config {orig_cfg}: {read_sysfs_snapshot(dev_after)}")
                except OSError as exc:
                    log_line(lines, f"Restore config {orig_cfg} failed: {exc}")

    if args.eject:
        log_line(lines, f"Sending SCSI STOP UNIT via sg_start --stop {args.device}")
        log_line(lines, run_cmd(["sg_start", "--stop", args.device]))
        for step in range(5):
            time.sleep(1.0)
            d = find_ipod_sysfs()
            lsusb_out = run_cmd(["lsusb", "-d", "05ac:"])
            snap = read_sysfs_snapshot(d) if d else {}
            log_line(lines, f"t+{step+1}s: lsusb=({lsusb_out}) snap={snap}")

    log_line(lines, f"Recent kernel USB/sd log:\n{run_cmd(['journalctl', '-k', '-n', '20', '--no-pager'])}")
    args.log.parent.mkdir(parents=True, exist_ok=True)
    args.log.write_text("\n".join(lines) + "\n")
    print(f"\nSaved probe log to {args.log}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
