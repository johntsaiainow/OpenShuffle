# OpenShuffle Hardware Identification

## Device

- Manufacturer: Apple
- Product: iPod Shuffle 3rd Generation
- USB VID: 0x05ac
- USB PID: 0x1302
- Host: Baihu
- OS: Ubuntu Linux

## Initial Detection

The device was successfully enumerated by Linux.

Further USB descriptor and firmware analysis pending.

## Safety

No firmware modification or flashing performed.

## Storage Discovery

- Linux block device: /dev/sda
- Stable device path: /dev/disk/by-id/usb-Apple_iPod_000A27001CDD6BBA-0:0
- Capacity: 2,025,842,688 bytes
- Logical sector size: 2048 bytes
- Filesystem: FAT (vfat)
- Volume UUID: 487A-08FD
- Disklabel reported by fdisk: DOS
- Read-only block device: confirmed

## Preservation

Original device was unmounted before setting block-level read-only mode.
Raw image acquisition is performed without modifying the source device.
