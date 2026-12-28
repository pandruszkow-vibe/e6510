# Dell Latitude E6510 → coreboot: findings & handoff

Handoff from a claude.ai session (Opus 5.5, 2026-12-14) to Claude Code.
Goal: assess and eventually produce a working coreboot port for the Dell
Latitude E6510 (and siblings E6410/E4310). Owner: Piotr Andruszków.

## Directory layout

```
archive/     GOLD originals, local-only (like the old bios/ rule — not in the public repo):
  bios/        Dell BIOS update executables; hashes in archive/bios/SHA256SUMS (+ top-level bios-SHA256SUMS).
               E6510 + E6410: A01, A03–A07, A09–A17 and P02 (A08 not found anywhere, re-checked 2026-12-28).
               Early revs via downloads.dell.com/bios/, A11–A17 via dl.dell.com FOLDER… URLs recovered through Wayback CDX. Table: docs/RELEASES.md.
  schematics/  Board schematics (PDF): Dell E6510 LA-5573P (DIS/ASICS single board), Dell E6410 LA-5471P (UMA) + LA-5472P (discrete)
  manuals/    Dell E6510 + E6410/ATG service manuals (PDF), MEC1609 datasheet (DS00002485A)
derived/     Derivation/decompilation outputs (regenerable, local-only):
  extracted/   32 dirs, e6510{e6410}{a01,a03–a07,a09–a17,p02}/ — PFS entries from archive/bios/; *.vbt carved only for a10 dirs so far (vbt.py carves any VBIOS on demand)
  ec-listing/  ec-e6510a10.s — ARC disassembly listing of the E6510 A10 EC firmware
docs/        Derived documentation: EC-FINDINGS.md, ME-PLAN.md, VBT-FINDINGS.md, RELEASES.md (+ RELEASES.txt)
log/         Work logs: NOTES.md (session log, newest at bottom) + coreboot build logs
adr/         Decision records index (INDEX.md); evidence lives in docs/
tools/       Self-written extractors (no third-party code):
  dellexe.py   find the zlib stream holding the PFS payload inside a 2010-11 Dell BIOS .exe
  pfs1.py      Dell PFS v1 walker → writes each entry as NN_<guid8>_<vertype><ver>.data/.meta
  ident.py     identify extracted entries (option ROM PCI IDs, signatures, strings)
  ec2elf.py    wrap raw EC image as ARC600 ELF for arc-elf32-objdump
  ifd.py       Intel flash descriptor parser (ICH8–6-series layout)
  vbt.py       carve VBT from Intel VBIOS + list child devices (enum labels per Linux intel_vbt_defs.h; pre-BDB155 dvo_port is legacy encoding)
  me6.py       list ME gen2 $MN2 manifests and $MME module names
  fpt.py       ME $FPT partition table parser
  scan.py      early signature/zlib scanner (superseded by dellexe.py)
coreboot-patches/  format-patch series vs coreboot main (see BASE.txt): 76205 + 90587 + build fix/E6510 variant; build logs in log/
testimg/     Bootable USB test images (dump/thermal/tsr/flashtools) + flash-roms/ coreboot ROMs — see testimg/README.md. QEMU-validated only; nothing yet run on hardware (e65-4a3).
.beads/      Issue tracker (bd, prefix e65); open work: bd ready
```

Usage: `python3 -I tools/dellexe.py archive/bios/E6510A10.exe x.pfs && python3 -I tools/pfs1.py x.pfs derived/extracted/e6510a10`

## Upstream coreboot status (checked 2026-12-14 against coreboot HEAD 54f66cdaf5 and Gerrit REST API)

- No Ironlake/Arrandale Dell board upstream. Only `lenovo/t410` (incl. X201 variant) and `packardbell/ms2290` use `NORTHBRIDGE_INTEL_IRONLAKE`.
- Dell in tree: gm45_latitude (E6400), snb_ivb_latitude, haswell_latitude, haswell_mxm_precision, desktops. EC driver: `src/ec/dell/mec5035` (178 lines: mouse/touchpad, cpu_ok, radio ctl, acpi enable, thermal-throttle allow).
- Gerrit 76205 `[WIP] mb/dell: Add Latitude E6410 (Ironlake/Ibex Peak)` — Nicholas Chin, ported blind from logs (MEC5045 EC, based on T410). Tested once by a third party: **did not boot**. Status NEW/WIP, last activity 2025-03-12 rebase, Jenkins build FAILS. Unresolved: "Need to check this value" (Kconfig), DRAM_RESET_GATE_GPIO=10 copied from T410 ("reset gate seems connected to an EC GPIO").
- Gerrit 76488 `[WIP] Add Latitude E4310` — based on 76205, "Doesn't boot".
- Relevant open Ironlake work: 90587 util/autoport Ironlake/Ibex Peak support (Chin, 2025-12) — key enabler; 89559 nb/ironlake chipset.cb; 94791 CMOS→devicetree; 95201 libgfxinit Ironlake LVDS presence-strap fix (libgfxinit patches belong on review.sourcearcade.org).
- No change mentions E6510.
- dell-flash-unlock (util/dell-flash-unlock in coreboot/libreboot) confirmed on E6410 and E4310; E6510 not listed but same EC family → very likely works (unverified).

## Hard constraints

- **CPU**: coreboot `cpu/intel/model_2065x` matches Arrandale only (CPUID 0x20650–0x20655). E6510 also shipped with **Clarksfield** quad-cores (i7-720QM/820QM/840QM/920XM/940XM, CPUID 0x106Ex): NO support anywhere in coreboot (no model_106ex; ironlake raminit drives the Arrandale QPI→GMCH link in `quickpath.c`, Clarksfield has on-die IMC/PCIe). Clarksfield = new silicon port, not realistic. Clarksfield units are NVS-only (no iGPU).
- **Raminit** (`nb/intel/ironlake/raminit.c`, 3637 lines RE'd MRC): DDR3 only, ≤2 ranks, x8/x16, unbuffered; chipset max 8 GB. Several `die()` paths on timing discovery.
- **ME 6 neutering**: Libreboot dropped X201 (Jan 2024) because fan control fails with a me_cleaner'd ME 6; ME 7+ unaffected. Also on X201 me_cleaner made SATA/USB vanish until `-w EFFS`.
- **libgfxinit** supports Arrandale (Ironlake gen) — fine for UMA boards.

## Findings from the Dell BIOS images (this session)

PFS v1 layout of E6510 A10 (identical structure for E6410 A10 and E6510 A05):

| # | content |
|---|---|
| 00 | 4 MiB system BIOS region only (no IFD/GbE; a `5AA5F00F` hit at 0x390b70 is a false positive inside flasher x86 code) |
| 01 | 224 KiB **EC firmware** (SMSC MEC50xx), project strings 040B / 18221M / Roush-I / Foose-I, build 08/12/11 (A05: 07/28/10). Has "- EC FLASH UPDATE -", SMBus master routines (smb_xfer, smb_quick_cmd), battery vendor table, acpi_init, GPIO names (PLTRST_DELAY#, nBKLGT_DET…). No fan/temp strings. |
| 02/03 | ME 6.0.21.1188 Ignition staging images ($FPT: FAD0, NFTP, FTPR, FAD1, IGRT; modules BUP / ROMP / IGRT_BUP) used during ME updates — NOT the factory ME region layout |
| 04 | **ME 6.2.0.1022** full update (A05: 6.1.2.1052). Modules: UPDATE BUP VE_FW_NAND KERNEL POLICY VENOM HOSTCOMM RSA CLS TDT MPC **QST** SESSMGR NET_STACK CONF_STACK IPT **ICC** |
| 05-07 | Intel VBIOS 8086:0046 ×3 with VBTs (extracted as .vbt) |
| 08 | NVIDIA VBIOS 10de:0a6c, GT218 "margaux7", 70.18.53.01.07 (NVS 3100M) |
| 09 | Intel RAID OROM 9.5.6.1003 |
| 10 | DeviceVM (Latitude ON) loader |
| 11-13 | metadata (`SystemName=Latitude E6510;Version=A010;Model=040B`) |

Key conclusions:
1. **QST (Quiet System Technology) lives in ME 6.2.** me_cleaner (gen2) keeps only ROMP+BUP → QST/thermal reporting gone. Strong candidate explanation for the X201 fan failure. Unproven for Dell: depends whether the MEC5045 reads CPU temp itself (PECI) or via PCH/ME thermal reporting over SMLink.
2. **E6410 and E6510 share** identical ME, Ignition images, RAID, DeviceVM; EC firmware differs in hash but same codebase/IDs. One port tree (`ironlake_latitude` with variants) is the right structure.
3. VBIOS build notes: Margaux = E6510, Rothschild/Fonseca = E6410. Notes say **"port A for eDP"** (CPU eDP, not LVDS) and there is a **"SwGfx Margaux"** (switchable graphics) variant — contradicts "non-switchable" marketing. Panel interface RESOLVED 2026-12-28 (e65-nqb): eDP, 2-lane — Dell VBIOS build strings ("port A for eDP" in all entry-05 ROMs), full VBT sweep, and the LA-5573P/LA-5471P schematics (retained in `archive/schematics/`) all agree; stock VBT child type INT_LFP/dvo4 is non-discriminating on BDB152–163. Keep WIP `PANEL_PORT_DP_A` + libgfxinit `eDP` pending `inteltool -g` PP_CONTROL confirmation from the dump image (e65-4a3). See docs/VBT-FINDINGS.md. libgfxinit Ironlake eDP is less exercised than LVDS.
4. NVIDIA VBIOS is obtainable from Dell's image → NVS boards can run it as an option ROM (non-libre).
5. Flash size / region layout still unknown — needs a real SPI dump.

## Blocked in the previous session (needs explicit user OK)

- Archiving bios/*.exe into S3 bucket `claude` (planned key prefix `archive/dell/latitude-e6x10/bios/`). The bucket's `fetch_url_to_object` gets HTTP 403 from downloads.dell.com; staging via a private GitHub repo was refused by the permission check. Alternatives: upload directly from a machine with S3 credentials, or fetch via the workstation.
- platomav/BIOSUtilities clone was refused; own tools replaced it.

## Next steps (ordered)

1. ~~**ARC disassembly of the EC firmware**~~ DONE 2026-12-14 → see `docs/EC-FINDINGS.md`: EC reads CPU/PCH temps + CPU energy from PCH SMLink1 thermal reporting (0x9A, cmd 0x40) — ME-dependent; no PECI/PWM/TACH use. Remaining: fan output path (BC-Link companion), failure behaviour, cpu_ok/DRAM reset GPIO. Original text: (`derived/extracted/e6510a10/01_*.data`). Ubuntu binutils-multiarch and capstone 5 lack ARC. Build GNU binutils with `--target=arc-elf32` (ARCompact / ARC600-family likely; confirm). Questions to answer: does the EC talk PECI directly? does it poll PCH thermal reporting / SMLink for CPU temp? fan control loop & any host-override / host-temperature EC command? the "CPU OK" handshake semantics (cf. `mec5035_cpu_ok`). Also find what drives DRAM reset gate.
2. **ME QST/thermal test plan**: DONE (dry) → `docs/ME-PLAN.md` (5 configs ranked; EC failure behaviour in EC-FINDINGS.md e65-fbi). Hardware matrix = bead e65-z5l, blocked on a unit + SPI programmer.
3. **Board port**: DONE (dry, build-tested) — patches 0001–0003 in `coreboot-patches/` vs base 7d7dde85f0: 76205+90587 cherry-picked, build fixed, restructured as `dell/ironlake_latitude` variants e6410/e6510 (both build NO_GFX_INIT, no payload). Still needs from real hardware under Dell BIOS: autoport logs (inteltool, ectool, superiotool, lspci -nnvvvxxxx, SPD, codec dumps), SPI dump (descriptor, ME region, GbE, flash size) — beads e65-4e1/e65-91h; testimg dump image collects most of it (e65-4a3).
4. **Bring-up rig** (highest leverage): SPI clip + programmer on a Pi, power-button GPIO, EHCI debug capture → agent-driven flash/boot/log loop.
5. Verify dell-flash-unlock on E6510.
6. Locate A11–A17 packages: DONE except A08 (not found anywhere) — via Wayback CDX FOLDER URLs; diffed in `docs/RELEASES.md` (EC frozen from A10, ME advances to 6.2.61.3535 at A17).

## Provenance

All files fetched 2026-12-14 from downloads.dell.com/bios/. Hashes in archive/bios/SHA256SUMS.
coreboot tree was a blob-less sparse clone of github.com/coreboot/coreboot (not included — re-clone).
