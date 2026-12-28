#!/bin/sh
/bin/busybox --install -s 2>/dev/null
cd /src/coreboot-flash; X=/src/coreboot/util/crossgcc/xgcc/bin/
mkdir -p /flashout
for b in e6510 e6410; do
  B=$(echo $b | tr a-z A-Z)
  cat > /tmp/fc.$b <<EOF
CONFIG_VENDOR_DELL=y
CONFIG_BOARD_DELL_LATITUDE_$B=y
CONFIG_PAYLOAD_SEABIOS=y
CONFIG_VGA_BIOS=y
CONFIG_VGA_BIOS_FILE="/vbios/$b.rom"
CONFIG_VGA_BIOS_ID="8086,0046"
CONFIG_NO_GFX_INIT=y
CONFIG_DEFAULT_CONSOLE_LOGLEVEL_7=y
EOF
  rm -rf build-$b; make -s obj=build-$b DOTCONFIG=build-$b/.config XGCCPATH=$X defconfig KBUILD_DEFCONFIG=/tmp/fc.$b >/dev/null 2>&1
  if make -j6 obj=build-$b DOTCONFIG=build-$b/.config XGCCPATH=$X > /flashout/build-$b.log 2>&1; then
    cp build-$b/coreboot.rom /flashout/flash-$b.rom; cp build-$b/.config /flashout/config-$b
    build-$b/cbfstool build-$b/coreboot.rom print > /flashout/cbfs-$b.txt; echo "ok $b"
  else echo "FAIL $b"; grep -E 'error:|Error [0-9]|\*\*\* ' /flashout/build-$b.log | head; fi
done
