#!/bin/sh
# Build E6x10 test disk images (rootless). Run from /home/piotr/e6510-imgbuild.
set -e
W=$(pwd); OUT=$W/out; mkdir -p $OUT
VER="e6x10-test $(date -u +%Y%m%d-%H%M) $(git -C broot/src/coreboot log -1 --format=%h 2>/dev/null)"
KVER=$(ls troot/lib/modules | head -1)

# --- initramfs ---
rm -rf iroot; mkdir iroot
tar -C troot --exclude=./lib/firmware --exclude=./boot --exclude=./usr/share/doc --exclude=./usr/share/man \
    --exclude=./usr/include --exclude=./var/cache -cf - . | tar -C iroot -xf -
mkdir -p iroot/usr/local/bin iroot/proc iroot/sys iroot/dev iroot/tmp iroot/mnt
cp broot/out/* iroot/usr/local/bin/
cp files/init iroot/init; chmod +x iroot/init
cp files/tsr.sh iroot/tsr.sh 2>/dev/null || echo 'echo "tsr: not built in this image"' > iroot/tsr.sh
[ -d files/tsr ] && cp -r files/tsr iroot/tsr
echo "$VER" > iroot/etc/e6x10-version
mkdir -p iroot/etc/modprobe.d; for m in dell_laptop dell_wmi dell_smbios dell_wmi_descriptor dell_rbtn nouveau iTCO_wdt iTCO_vendor_support; do echo "blacklist $m"; echo "install $m /bin/false"; done > iroot/etc/modprobe.d/e6x10.conf
K=iroot/lib/modules/$KVER/kernel
for d in $K/drivers/*; do case $(basename $d) in usb|ata|scsi|gpu|i2c|hwmon|platform|char|mfd|watchdog|misc|input|hid|acpi|thermal|video|cpufreq|mmc|block|leds|base|pci|nvme) ;; *) rm -rf $d;; esac; done
for d in $K/drivers/gpu/drm/*; do case $(basename $d) in i915|display|ttm|*.ko*) ;; *) rm -rf $d;; esac; done
for d in $K/fs/*; do case $(basename $d) in fat|nls|ext4|jbd2|*.ko*) ;; *) rm -rf $d;; esac; done
rm -rf $K/net $K/drivers/usb/gadget $K/sound/soc $K/sound/usb $K/sound/firewire $K/sound/isa
unshare -r chroot iroot /sbin/depmod -a $KVER
(cd iroot && unshare -r sh -c 'find . | cpio -o -H newc -R 0:0 2>/dev/null' | zstd -19 -T0 -q > $OUT/initramfs.zst)
cp troot/boot/vmlinuz-lts $OUT/vmlinuz
ls -la $OUT/initramfs.zst $OUT/vmlinuz

# --- disk images ---
CMD="iomem=relaxed loglevel=4 modprobe.blacklist=dell_laptop,dell_wmi,dell_smbios,dell_wmi_descriptor,dell_rbtn,nouveau,iTCO_wdt"
mkimg() { # mkimg <name> <default-mode>
  img=$OUT/$1.img; rm -f $img; truncate -s 1G $img
  echo 'label: dos
start=2048, type=c, bootable' | sfdisk -q $img
  OFF=$((2048*512)); SECS=$(( (1024*1024*1024 - OFF) / 512 ))
  mkfs.vfat -F 32 -n E6X10TEST --offset 2048 $img $((SECS/2)) >/dev/null
  dd if=broot/usr/share/syslinux/mbr.bin of=$img bs=440 count=1 conv=notrunc status=none
  cat > /tmp/syslinux.cfg <<EOF
UI menu.c32
PROMPT 0
TIMEOUT 80
DEFAULT $2
MENU TITLE E6x10 test image ($1) - nothing on the laptop is modified
LABEL dump
  MENU LABEL dump: read-only hardware dump (autoport logs, SPD, MCHBAR, flash READ, VBT)
  LINUX /boot/vmlinuz
  INITRD /boot/initramfs.zst
  APPEND e6x10.mode=dump $CMD
LABEL thermal
  MENU LABEL thermal: 60s idle / 300s stress / 120s cooldown, log temps + fan
  LINUX /boot/vmlinuz
  INITRD /boot/initramfs.zst
  APPEND e6x10.mode=thermal $CMD
LABEL auto
  MENU LABEL auto: after a TSR run (coreboot) collect post-TSR telemetry, else show help
  LINUX /boot/vmlinuz
  INITRD /boot/initramfs.zst
  APPEND e6x10.mode=auto $CMD
MENU SEPARATOR
LABEL tsr-e6510
  MENU LABEL TSR: run coreboot ramstage (Latitude E6510) from RAM on top of stock BIOS
  KERNEL mboot.c32
  APPEND /coreboot/tsr-e6510.elf
LABEL tsr-e6410
  MENU LABEL TSR: run coreboot ramstage (Latitude E6410) from RAM on top of stock BIOS
  KERNEL mboot.c32
  APPEND /coreboot/tsr-e6410.elf
LABEL tsr-qemu
  MENU LABEL TSR: QEMU q35 (development test only)
  KERNEL mboot.c32
  APPEND /coreboot/tsr-qemu-q35.elf
MENU SEPARATOR
EOF
  [ "$1" = e6x10-flashtools ] && cat >> /tmp/syslinux.cfg <<EOF
MENU SEPARATOR
LABEL backup
  MENU LABEL FLASHTOOLS backup: read flash twice, verify, save to BACKUP/<serial>/ (read-only)
  LINUX /boot/vmlinuz
  INITRD /boot/initramfs.zst
  APPEND e6x10.mode=backup $CMD
LABEL unlock
  MENU LABEL FLASHTOOLS unlock: dell-flash-unlock (EC flash-descriptor override; asks first)
  LINUX /boot/vmlinuz
  INITRD /boot/initramfs.zst
  APPEND e6x10.mode=unlock $CMD
LABEL flash
  MENU LABEL FLASHTOOLS flash coreboot (BIOS region only; needs backup + typed confirmation)
  LINUX /boot/vmlinuz
  INITRD /boot/initramfs.zst
  APPEND e6x10.mode=flash $CMD
LABEL restore
  MENU LABEL FLASHTOOLS restore stock BIOS region from BACKUP/<serial>/ (typed confirmation)
  LINUX /boot/vmlinuz
  INITRD /boot/initramfs.zst
  APPEND e6x10.mode=restore $CMD
EOF
  cat >> /tmp/syslinux.cfg <<EOF
MENU SEPARATOR
LABEL shell
  MENU LABEL shell: basic info + busybox shell
  LINUX /boot/vmlinuz
  INITRD /boot/initramfs.zst
  APPEND e6x10.mode=shell $CMD
LABEL off
  MENU LABEL power off
  COM32 poweroff.c32
EOF
  M="-i $img@@$OFF"
  mmd $M ::/boot ::/syslinux ::/TELEMETRY
  mcopy $M $OUT/vmlinuz $OUT/initramfs.zst ::/boot/
  for f in menu.c32 libutil.c32 libcom32.c32 poweroff.c32 mboot.c32; do mcopy $M broot/usr/share/syslinux/$f ::/syslinux/; done
  mcopy $M /tmp/syslinux.cfg ::/syslinux/syslinux.cfg
  echo "$VER" > /tmp/VERSION.txt; mcopy $M /tmp/VERSION.txt ::/VERSION.txt
  [ -d files/coreboot ] && mcopy -s $M files/coreboot ::/
  mkdir -p broot/img; mv $img broot/img/
  unshare -rmpf --mount-proc=broot/proc chroot broot /usr/bin/syslinux --offset $OFF --directory /syslinux --install /img/$(basename $img)
  mv broot/img/$(basename $img) $img
  echo "built $img (default: $2)"
}
mkimg e6x10-dump dump
mkimg e6x10-thermal thermal
mkimg e6x10-tsr auto
mkimg e6x10-flashtools backup
