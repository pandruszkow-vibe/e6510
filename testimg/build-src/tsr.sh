# sourced by /init in mode=tsr. Runs coreboot ramstage from RAM on top of the stock BIOS.
# Nothing is written to flash/CMOS. Power-cycle returns the machine to the stock BIOS.
base
P=$(cat /sys/class/dmi/id/product_name 2>/dev/null)
case "$P" in
  *E6510*) B=e6510 ;; *E6410*) B=e6410 ;; *Standard*PC*Q35*|*Q35*) B=qemu-q35 ;; *) B="" ;;
esac
echo "product=$P board=$B" >> run.txt
ELF=/mnt/stick/coreboot/tsr-$B.elf
if [ -z "$B" ] || [ ! -s "$ELF" ]; then echo "no TSR image for '$P'" | tee -a run.txt; return 0; fi
# memory needed: 0x09000000..0x10000000 must be plain System RAM
sh_step tsr-memcheck 'grep "System RAM" /proc/iomem; grep "System RAM" /proc/iomem | grep -v "^ " | while IFS="-: " read a b r; do [ $((0x$a)) -le $((0x100000)) ] && [ $((0x$b)) -ge $((0x10000000)) ] && echo RANGE-OK; done | grep -q RANGE-OK' 
grep -q '^END.tsr-memcheck.*rc=0' $STEPS || { echo "memory layout check failed - not jumping" | tee -a run.txt; return 0; }
cp "$ELF" /tmp/tsr.elf && sha256sum /tmp/tsr.elf > tsr-elf.sha256
sh_step tsr-pre 'lspci -nnvvv; echo; cat /proc/iomem; echo; inteltool -g 2>&1 | head -400'
printf 'START\tkexec-coreboot\t%s\t%s\n' "$(cut -d' ' -f1 /proc/uptime)" "$B" >> $STEPS
echo "jumped=$(date -u +%FT%TZ) board=$B" >> run.txt
echo "If this run ends without a posttsr folder: coreboot hung. Photo of the screen = telemetry." > NOTE-if-no-posttsr.txt
kexec -d -l /tmp/tsr.elf --type=multiboot-x86 > kexec-load.txt 2>&1; rc=$?
echo "kexec-load rc=$rc" >> run.txt
if [ $rc != 0 ]; then echo "kexec load failed (see kexec-load.txt)"; tail -20 kexec-load.txt; return 0; fi
sync; cd /; umount /mnt/stick; sync
clear
echo "Jumping into coreboot ramstage ($B) in 3 s. coreboot prints to this screen."
echo "If it stops: PHOTOGRAPH THE SCREEN, then hold the power button for 10 s."
echo "Success = it boots back into this stick and writes TELEMETRY/*-posttsr."
sleep 3
kexec -e
echo "kexec -e returned?!"; sleep 30; poweroff -f
