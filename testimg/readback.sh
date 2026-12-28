#!/bin/sh
# Copy telemetry from an E6x10 test stick into E6510/telemetry/ for analysis.
# usage: readback.sh [--clear]      (--clear empties TELEMETRY/ on the stick afterwards)
# Needs no root: uses udisksctl to mount the FAT partition labelled E6X10TEST.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
DEST="$HERE/telemetry"
DEV=$(readlink -f /dev/disk/by-label/E6X10TEST 2>/dev/null || true)
[ -b "$DEV" ] || { echo "No partition labelled E6X10TEST found. Plug the stick in."; exit 1; }
MNT=$(lsblk -no MOUNTPOINT "$DEV" | head -1)
if [ -z "$MNT" ]; then
  udisksctl mount -b "$DEV" >/dev/null
  MNT=$(lsblk -no MOUNTPOINT "$DEV" | head -1); MOUNTED_BY_US=1
fi
[ -d "$MNT/TELEMETRY" ] || { echo "$MNT has no TELEMETRY folder"; exit 1; }
STAMP=$(date +%Y%m%d-%H%M%S)
mkdir -p "$DEST/$STAMP"
cp -r "$MNT/TELEMETRY/." "$DEST/$STAMP/"
cp "$MNT/VERSION.txt" "$DEST/$STAMP/" 2>/dev/null || true
echo "Copied to $DEST/$STAMP:"
for d in "$DEST/$STAMP"/*/; do
  [ -d "$d" ] || continue
  n=$(basename "$d"); s="incomplete"
  [ -f "$d/DONE" ] && s="done"
  last=$(grep '^START' "$d/steps.tsv" 2>/dev/null | tail -1 | cut -f2)
  fails=$(grep -c 'rc=[1-9]' "$d/steps.tsv" 2>/dev/null || true)
  echo "  $n: $s, last step started: ${last:-none}, steps with non-zero rc: ${fails:-0}"
done
( cd "$DEST" && tar czf "$STAMP.tar.gz" "$STAMP" ) && echo "Archive: $DEST/$STAMP.tar.gz"
if [ "$1" = "--clear" ]; then rm -rf "$MNT/TELEMETRY/"*; sync; echo "Cleared TELEMETRY on the stick."; fi
[ -n "$MOUNTED_BY_US" ] && udisksctl unmount -b "$DEV" >/dev/null && echo "Unmounted $DEV."
echo "Tell Claude: telemetry is in E6510/telemetry/$STAMP"
