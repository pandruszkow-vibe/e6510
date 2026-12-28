#!/bin/sh
# build TSR coreboot images inside the Alpine chroot
cd /src/coreboot
CMDL="e6x10.mode=posttsr iomem=relaxed loglevel=4 modprobe.blacklist=dell_laptop,dell_wmi,dell_smbios,dell_wmi_descriptor,dell_rbtn,nouveau,iTCO_wdt"
mkdir -p /tsrout
for b in e6510 e6410 qemu-q35; do
  case $b in
    e6510) B='CONFIG_VENDOR_DELL=y
CONFIG_BOARD_DELL_LATITUDE_E6510=y' ;;
    e6410) B='CONFIG_VENDOR_DELL=y
CONFIG_BOARD_DELL_LATITUDE_E6410=y' ;;
    qemu-q35) B='CONFIG_VENDOR_EMULATION=y
CONFIG_BOARD_EMULATION_QEMU_X86_Q35=y' ;;
  esac
  cat > /tmp/dc.$b <<EOF
$B
CONFIG_TSR_RAM_BOOT=y
CONFIG_CONSOLE_USE_ANSI_ESCAPES=n
CONFIG_CPU_QEMU_X86_NO_SMM=y
CONFIG_NO_GFX_INIT=y
CONFIG_PAYLOAD_SEABIOS=y
CONFIG_USE_OPTION_TABLE=n
CONFIG_DEFAULT_CONSOLE_LOGLEVEL_7=y
EOF
  rm -rf build-$b; make -s obj=build-$b DOTCONFIG=build-$b/.config defconfig KBUILD_DEFCONFIG=/tmp/dc.$b >/dev/null 2>&1
  grep -E 'TSR_RAM_BOOT|NO_SMM|HAVE_SMI_HANDLER=|ROM_SIZE=|CBFS_SIZE=|PAYLOAD_LINUX' build-$b/.config | tr '\n' ' '; echo
  if make -j6 obj=build-$b DOTCONFIG=build-$b/.config > /tsrout/build-$b.log 2>&1; then
    cp build-$b/coreboot.rom /tsrout/$b.rom; cp build-$b/cbfs/fallback/ramstage.elf /tsrout/$b-ramstage.rmod
    echo "ok $b"; else echo "FAIL $b"; grep -E 'error|Error' /tsrout/build-$b.log | head -8; fi
done
