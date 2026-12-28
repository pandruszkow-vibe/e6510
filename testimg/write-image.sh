#!/bin/sh
# Write an E6x10 test image to a USB stick (>= 1 GB). Everything on the stick is erased.
# usage: write-image.sh <image.img|image.img.zst> /dev/sdX
set -e
IMG=$1; DEV=$2
[ -f "$IMG" ] && [ -b "$DEV" ] || { echo "usage: $0 <image> /dev/sdX"; lsblk -dno NAME,SIZE,TRAN,MODEL | grep usb; exit 1; }
TRAN=$(lsblk -dno TRAN "$DEV"); RM=$(lsblk -dno RM "$DEV")
[ "$TRAN" = usb ] || { echo "Refusing: $DEV is not a USB device (TRAN=$TRAN)."; exit 1; }
[ "$RM" = 1 ] || echo "Note: $DEV is not flagged removable."
if lsblk -no MOUNTPOINT "$DEV" | grep -qE '^/$|^/boot|^/home'; then echo "Refusing: $DEV holds a system mount."; exit 1; fi
lsblk "$DEV"
printf "ERASE %s (%s) and write %s? type YES: " "$DEV" "$(lsblk -dno SIZE,MODEL "$DEV")" "$(basename "$IMG")"; read a; [ "$a" = YES ] || exit 1
for p in $(lsblk -lno NAME "$DEV" | tail -n +2); do udisksctl unmount -b /dev/$p 2>/dev/null || true; done
case "$IMG" in *.zst) zstd -dc "$IMG" ;; *) cat "$IMG" ;; esac | sudo dd of="$DEV" bs=4M conv=fsync status=progress
sync; echo "Done. Boot the Latitude from it (F12 -> USB). Menu default runs automatically after 8 s."
