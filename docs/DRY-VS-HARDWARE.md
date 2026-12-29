# What actually needs hardware? — reclassification of the "needs hardware" set (2026-12-28)

Question: which items currently labelled hardware-blocked can in fact be
worked out from the retained blobs (Dell BIOS packages, EC firmware, ME
images, VBIOS/VBTs) and schematics already in `archive/`? Method probes:
schematic text search, VBT block-41/42 pointer decode, BIOS-region strings.

## A. Fully decidable dry (no hardware needed at all)

| Item | Blob/method | Notes |
|---|---|---|
| EC GPIO102 sequencing; cmd 0xFA/4 persistence across S3; gp-225 flag lifecycle; CPU_OK watchdog timer unit (0x28500) | EC disassembly listing `derived/ec-listing/ec-e6510a10.s` (table-driven GPIO block F0_C4xx–C7xx; power-state machine) | e65-idv remainder + FAN-GOVERNOR open questions. Full MEC1609 register map would help pin→reg/bit mapping; the 16 pp summary datasheet lacks it — a full datasheet download is itself archival work. |
| EC fan curves / thermal tables (zone descriptors, thresholds desc+0x1C/+35, nominal RPM table @0x20EB4, hysteresis) | EC listing data tables | Gives the *expected* fan/thermal behaviour without running anything; the dry half of the thermal test. |
| SPI flash chip part + size (BOM) | Schematics: both `W25Q32BVSSIG` (4 MiB) and `W25Q64BVSSIG` (8 MiB) footprints appear on the LA-5573P PCH sheet (same pair on LA-5471P); ECO "U13 change from W25X32 to W25Q32" | Stuffing/BOM pages disambiguate which is the BIOS flash — matters: our flash ROMs assume 12 MiB. Region-layout estimate can follow from Dell flasher/update-package strings too. Probe done 2026-12-28; BOM resolution is the remaining step. |
| VBT block-42 panel register programming (LVDS/PP regs per panel_type) | Entry-size-aware decode of blocks 41/42 (fp entries are 32-byte in BDB 163; first entries are template modes — panel_type selects the real one) | May settle the DP-A vs `DPD_` net-naming question without `inteltool -g`. Quick probe 2026-12-28 confirms pointers/sizes parse; full per-entry decode still to do. |

## B. Mostly dry (static reconstruction covers most of the value; hardware only confirms)

| Bead (part) | Dry path | Residual hardware need |
|---|---|---|
| e65-91h GPIO placeholders | Coordinate-aware schematic extraction (`pdftohtml -xml` bounding boxes) to rebuild the PCH GPIO pin→net table for LA-5573P **and** LA-5471P → mode/direction per pin from net functions (e.g. `USB_OCn#` inputs) → audit `gpio.c`. Plain `pdftotext -layout` interleaves columns (tried; pin sets match but nets scramble). | Exact level/blink/invert bits + register snapshot = autoport dump. |
| e65-91h HDA placeholders | Decompress Dell BIOS region (entry 00 is compressed — no plaintext DSDT/verb strings; needs UEFITool-class unpacking) → Dell's own Azalia verb table + DSDT `_PRT`/`_CRS` → compare against WIP `hda_verb.c` (codec part already confirmed identical). | Runtime codec register dump for exactness. |
| e65-4e1 autoport logs | DSDT (PCI IRQ routing, device resources), VBT, schematic net tables reconstruct most of autoport's output. SPD is runtime-read by raminit (coreboot does this dynamically; schematic gives slot/channel/rank topology). | The register snapshot itself (inteltool/ectool output) and any value that is a *result* (trained timings, straps as-programmed). |
| e65-z5l ME matrix (prep + prediction) | Build all 5 ME-PLAN region variants dry; verify FPT/module sets. Identify the SMLink-thermal module by Huffman-decompressing ME 6.2 modules (me_cleaner-style gen2 unpacking) and string/xref analysis → predicts which configs can serve thermal data. | Pass/fail verdict per config (one confirmation run instead of a blind matrix). |
| dell-flash-unlock on E6510 | Static audit: libreboot `dell-flash-unlock` source (in `testimg/build-src/`) vs our EC mailbox map (cmds used vs handlers @0x8F00 table) → predict support + exact sequence. | The actual unlock/flash operation. |

## C. Partially dry (meaningful progress possible; the bead's core stays hardware)

| Bead | Dry part | Hard core |
|---|---|---|
| e65-cu8 raminit dry run | Algorithm-level diff: Dell's MRC binary inside the BIOS region vs coreboot's RE'd `raminit.c` (timing discovery, `die()` paths, strap handling). GUID hunt + disassembly done 2026-12-29: PEI FV @0x380000 in A17 BIOS region enumerated (`tools/pei_fv_list.py`, 42 FFS files). **Live Arrandale MRC = #12 `d4ee25ea-0b48-43ae-a016-4d6e8b6c43b3`** (72,256 B @FV+0x18290): entry CPUID-gates `(EAX&0x0fff0ff0)==0x20650` (Arrandale 0x20655 passes; also accepts 0x106f0 Westmere-EP), SMBus SPD reads (cmd 0x4c), indirect MCHBAR/PCIEXBAR bases, u16 timing matrices in .data. The larger #13 `28ab62ab…` (107,904 B) is a Nehalem-only MRC (gate `==0x106e0`, rejects Arrandale) shipped dormant in the shared FV — size/MCHBAR evidence alone misled round 1. #10 `79aa6086…` is a CPU-branched MCH register/config PEIM (0x20650+0x106e0 branches, `MemoryConfig` strings), #14 `92685943…` is PEI Core by strings. Algorithm diff vs coreboot raminit: vendor is table-driven (timing matrices, register scripts) with HOB-cached training; coreboot computes timings arithmetically from SPD. All PEIMs stripped; table semantics inferred from strides. | Comparing *decisions on a real SPD/DIMM* against Dell MCHBAR values needs the dump. |
| e65-4a3 thermal | EC curves (A) = expected RPM/threshold behaviour. | Actual temperatures, fan acoustics, stress behaviour. |
| e65-4a3 TSR | Static review of ramstage device/GPIO init vs schematics; QEMU q35 loop already validated the mechanism. | Ironlake ramstage actually running on stock-BIOS RAM init. |

## D. Genuinely hardware (no static shortcut)

- Running dump/thermal/tsr images and reading back telemetry (e65-4a3 execution).
- SPI dump *contents*: descriptor instance, GbE MAC, ME region instance, serials.
- ME config pass/fail verdicts; any flashing/unlocking operation.
- Bring-up rig assembly; EHCI debug capture of a boot.
- Final confirmations that are register snapshots by nature
  (`inteltool -g` PP_CONTROL, GPIO levels as-programmed).

## Consequence

The bead titles e65-4e1/e65-91h/e65-z5l overstate their hardware
dependence. Dry sub-beads were filed for the A/B items (EC listing traces,
thermal-table extraction, schematic coordinate extraction, BIOS-region
decompression, ME module identification, flash BOM resolution, VBT
block-42 decode, flash-unlock audit). Hardware remains the *confirmation*
step — much cheaper than the current framing, where hardware is the
*discovery* step.
