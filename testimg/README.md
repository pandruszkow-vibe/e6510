# E6x10 bootable test images (stock BIOS, nothing persistent changed)

Three 1 GiB legacy-BIOS (MBR + syslinux) images. They hold the same menu and differ only in the entry that runs
after 8 s. Write one to a USB stick (≥ 1 GB), boot the Latitude from it (F12 → USB), and it writes telemetry to
the stick (`TELEMETRY/NNNN-<mode>/`). Then it powers off.

| image | default entry | what it does | time |
|---|---|---|---|
| `e6x10-dump.img.zst` | dump | read-only hardware dump: lspci/dmidecode/ACPI, **autoport logs + generated port**, SPD (i2cdump 0x50–0x57), inteltool `-g -r -m -e -d -P -M -s` (MCHBAR = Dell MRC result for the raminit dry run), intelmetool, EC RAM, **flash READ** (flashrom `-r`, never writes), i915 VBT + display info + EDID (eDP vs LVDS), HDA codecs. Riskier probes (superiotool, `inteltool -f`) run last. | ~3–5 min |
| `e6x10-thermal.img.zst` | thermal | 60 s idle, 300 s `stress-ng`, 120 s cooldown; logs coretemp, dell-smm fan RPM/temps and ACPI thermal zones every 1 s to `thermal.csv`. Aborts the stress if a core reaches 95 °C. Read-only (never sets the fan). | ~8 min |
| `e6x10-tsr.img.zst` | auto | **pick "TSR: E6510" by hand** (or E6410). syslinux `mboot.c32` loads coreboot's ramstage plus a RAM copy of the image and enters it on top of the stock BIOS's RAM init. coreboot → SeaBIOS → this stick → `auto` sees BIOS vendor = coreboot and records **posttsr** telemetry (`cbmem -c` coreboot log, coreboot ACPI tables, lspci, GPIOs, EC, sensors). | ~2 min |
| `e6x10-uni.img.zst` | dump | **Uniimage: every mode on one stick** — dump / thermal / auto / TSR: E6510 / TSR: E6410 / TSR: QEMU / backup / unlock / flash / restore / shell, defaults to `dump`. Same initramfs as the split images; embedded TSR ELFs and flash ROMs are the current builds. Recommended single-stick choice. | mode-dependent |

## Why it's safe
- Nothing writes SPI flash, CMOS/RTC, EC settings, fan control or NVRAM. The machine is legacy-BIOS only, so there are no EFI variables.
- Kernel cmdline blacklists dell_laptop/dell_wmi/dell_smbios/dell_rbtn/nouveau/iTCO_wdt. `iomem=relaxed` only relaxes MMIO *reads* for inteltool.
- The TSR coreboot build (patches in `build-src/coreboot-tsr-patches/`) suppresses CMOS/RTC writes and SPI write/erase,
  never installs SMM, never fires SMIs (Dell's SMM stays resident) and never runs raminit. CBFS comes from RAM.
  EC commands coreboot sends (CPU_OK, ACPI enable…) only change volatile EC RAM.
- Worst case for any image is a hang. **Hold power 10 s** and the next boot is the untouched stock BIOS.

## If the TSR run hangs
coreboot mirrors its console to the VGA text screen. **Take a photo of the screen** before power-cycling. That photo
is the telemetry. A run that wrote `NNNN-…` but no `posttsr` folder means coreboot stopped before the payload.

## Usage
```bash
./write-image.sh images/e6x10-dump.img.zst /dev/sdX     # refuses non-USB disks, asks for YES
# boot the laptop from it; repeat with thermal / tsr (or use the menu on any image)
./readback.sh            # copies TELEMETRY into ../telemetry/<timestamp>/ (+ .tar.gz); add --clear to empty the stick
```
Then tell Claude the folder name. Suggested order: **dump → thermal → tsr**. Run dump at least once before the first flash of anything.

## Download (GitHub Releases)

Prebuilt images are published as GitHub Release assets (semver tags):
**v1.0.0** — https://github.com/pandruszkow-vibe/e6510/releases/tag/v1.0.0
(assets: `e6x10-dump.img.zst`, `e6x10-thermal.img.zst`, `e6x10-tsr.img.zst`,
`e6x10-flashtools.img.zst`, `e6x10-uni.img.zst`). Verify with `./images/SHA256SUMS` in this repo
against the tag. Versioning: MAJOR = image/init format changes, MINOR = new
modes/tools, PATCH = rebuilds/fixes. Flash ROMs are *not* release assets —
they live in the S3 gold bucket (`testimg/flash-roms/`) and locally under
`flash-roms/`; rebuild with `make bios` before relying on them.

## Validated here (QEMU q35, KVM)
- dump: full run via BIOS → syslinux → default entry; all steps logged, clean power-off.
- thermal: smoke-tested in QEMU (no coretemp/dell-smm there, so only the CSV and stress plumbing).
- TSR: complete loop with the `qemu-q35` TSR build: syslinux mboot → coreboot ramstage from RAM (VGA console
  visible) → coreboot's SeaBIOS → stick → posttsr telemetry incl. `cbmem -c`. The E6510/E6410 builds use the same
  mechanism but are untested on hardware (no romstage ran, so Ironlake ramstage has never run this way).

## Layout of the TSR ELF (`tools: build-src/mktsr.py`)
Multiboot v1 ELF: shim @0x0A000000 (pushes cbmem_top=0x0A000000, jumps to ramstage), ramstage rmodule relocated
offline to 0x0A100000, coreboot.rom copy @0x0C000000 (`CONFIG_TSR_ROM_RAM_BASE`). Needs ≥ 512 MiB RAM.
Linux `kexec` was the first plan but Alpine's kernel boots with `kexec_load_disabled=1`, so syslinux `mboot.c32` replaced it.

## Added 2026-12-15: flash tools + flashable coreboot (use only after dump/TSR look good)
- `images/e6x10-flashtools.img.zst`: same menu plus FLASHTOOLS entries. **The default entry is `backup`, which is read-only**:
  flashrom reads the chip twice and keeps the image only if both reads match (`BACKUP/<DMI serial>/backup.bin` + sha256; full chip,
  or fd+bios+gbe regions if the ME region is read-locked).
  - `unlock`: libreboot's `dell-flash-unlock` (confirmed on E6410). The first run sets Flash Descriptor Override in the EC;
    then **shut down** (do not reboot), boot `unlock` again to confirm. Asks for `UNLOCK`.
  - `flash`: writes `coreboot/flash-<model>.rom` with `flashrom --ifd -i bios` (BIOS region only; descriptor/ME/GbE untouched).
    Refuses unless the model matches, a hash-verified backup of *this* serial is on the stick, and image size == chip size.
    Asks for `FLASH e6510`.
  - `restore`: writes the BIOS region back from `BACKUP/<serial>/backup.bin` (same checks; asks for `RESTORE`).
    It only helps while the machine still boots something. A coreboot that does not boot still needs a clip.
- `flash-roms/flash-e6510.rom`, `flash-e6410.rom` (12 MiB, no IFD): coreboot port + SeaBIOS + Dell Intel VBIOS 33.28 (from A17)
  as `pci8086,0046.rom` + Arrandale microcode. Built from `coreboot-patches/` (no TSR patches). Configs and CBFS listings alongside.
  **Never tested on hardware.** If the chip turns out not to be 12 MiB, the flash entry refuses; rebuild with the right size.
QEMU-checked: backup records failed reads and saves nothing without an SPI chip; flash refuses an unsupported model.
