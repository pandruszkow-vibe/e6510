# Dell Latitude E6510 → coreboot

Reverse-engineering / coreboot port for the Dell Latitude E6510 (and sibling
E6410/E4310). Owner: Piotr Andruszków. Repo: github.com/pandruszkow-vibe/e6510
(code and docs only; gold binaries stay in the local archive).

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
docs/        Derived documentation: EC-FINDINGS.md, ME-PLAN.md, FAN-GOVERNOR.md, VBT-FINDINGS.md, BIOS-FINDINGS.md, DSDT-FINDINGS.md, UPSTREAM-STATUS.md, DRY-VS-HARDWARE.md, RELEASES.md (+ RELEASES.txt)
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
coreboot-patches/  format-patch series vs coreboot main (see BASE.txt): 76205 + 90587 + build fix/E6510 variant (+0004 pending build verification); build logs in log/
testimg/     Bootable USB test images (dump/thermal/tsr/flashtools) + flash-roms/ coreboot ROMs — see testimg/README.md. QEMU-validated only; nothing yet run on hardware (e65-4a3).
Makefile     Top-level build driver: toolchain/patches/config/build in the scratch coreboot tree ($(CB), default ~/e6510-build/coreboot) — `make help`
.beads/      Issue tracker (bd, prefix e65); open work: bd ready
```

Usage: `python3 -I tools/dellexe.py archive/bios/E6510A10.exe x.pfs && python3 -I tools/pfs1.py x.pfs derived/extracted/e6510a10`

## Status (2026-12-28)

Done (dry, no hardware yet):
- EC firmware fully mapped: CPU temp comes only from PCH SMLink1 thermal
  reporting (ME-produced); failure → 0 °C → fan minimum. Fan path, host
  mailbox (~150 cmds), CPU_OK handshake, and DRAM reset gate (EC GPIO102)
  all traced — `docs/EC-FINDINGS.md`, `docs/ME-PLAN.md`, `docs/FAN-GOVERNOR.md`.
- Panel = 2-lane eDP (VBT sweep + build strings + schematics) —
  `docs/VBT-FINDINGS.md`; BIOS PFS/ME/VBIOS inventory — `docs/BIOS-FINDINGS.md`.
- Board port `dell/ironlake_latitude` (variants e6410/e6510) in
  `coreboot-patches/` 0001–0004: re-verified on coreboot HEAD 3c74bc4d
  (2026-12-28) — E6510 NO_GFX_INIT, E6510 libgfxinit and E6410 libgfxinit
  all build rc=0 (canonical crossgcc C+Ada). Patch 0004 = EC-owned DRAM
  reset gate + mainboard smihandler (mec5035 ACPI enable).
- Project dashboard: `make dashboard` (local) and GitHub Pages at
  https://pandruszkow-vibe.github.io/e6510/ (`make pages` republishes).
- Measurement USB images (testimg dump/thermal/tsr/flashtools) are published
  as **GitHub Releases with semver tags** (first: v1.0.0) — see
  `testimg/README.md` “Download (GitHub Releases)”.
- Bootable test images (dump/thermal/tsr/flashtools) built and
  QEMU-validated — `testimg/README.md`.

Blocked on hardware (beads e65-*):
- e65-4a3: run testimg dump → thermal → tsr on a real E6510, read back telemetry.
- e65-4e1: autoport logs + SPI dump (IFD/ME/GbE/flash size) from a real unit.
- e65-91h: replace E6510 GPIO/HDA placeholders with dump values (audit done;
  values still placeholder until autoport).
- e65-z5l: ME config test matrix on hardware; e65-idv remainder (EC GPIO102
  sequencing trace + hardware confirm); e65-cu8 raminit dry run vs dump.
- Bring-up rig (SPI clip/programmer, power-button GPIO, EHCI debug) is the
  highest-leverage hardware step; dell-flash-unlock verification on E6510
  still open.

## Key constraints

- **Arrandale only**: Clarksfield CPUs (i7-720QM etc.) have no coreboot
  support path — target UMA/Arrandale units. Raminit: DDR3, ≤8 GB.
- **Do not neuter ME 6** without a host fan governor: the EC fan loop
  depends on ME thermal reporting (see above).
- Details: `docs/UPSTREAM-STATUS.md` (incl. Gerrit 76205/90587 state).

## Documentation map

- `docs/EC-FINDINGS.md` — EC disassembly findings (thermal path, fan, mailbox, GPIO102).
- `docs/ME-PLAN.md` — ME 6 configuration plan and hardware test matrix.
- `docs/FAN-GOVERNOR.md` — host-side fan governor design (ME-free fallback).
- `docs/VBT-FINDINGS.md` — panel interface evidence (eDP verdict).
- `docs/BIOS-FINDINGS.md` — Dell BIOS package/PFS/ME/VBIOS inventory and conclusions.
- `docs/UPSTREAM-STATUS.md` — upstream/Gerrit snapshot (2026-12-14) + hard constraints.
- `docs/DRY-VS-HARDWARE.md` — what still needs hardware vs what static blob/schematic analysis can settle.
- `docs/DSDT-FINDINGS.md` — Dell vs coreboot DSDT comparison (EC inclusion fixed by patch 0006; remaining gaps listed).
- `docs/annex-e6510-manifest.csv` — all-OS E6510 binary annex index (26 Dell catalog packages in S3 `annex-e6510/`, with MD5s/source URLs).
- `docs/annex-e6410-manifest.csv` — E6410 annex delta (2 model-specific packages in S3 `annex-e6410/`; other 24 catalog paths deduped to the E6510 annex).
- `docs/RELEASES.md` — per-release BIOS/EC/ME/VBIOS table.
- `adr/INDEX.md` — decision records (what was decided and why).
- `log/NOTES.md` — session log. `testimg/README.md` — test image usage/safety.

## License

GPL-2.0-or-later (see `LICENSE`), except where individual files state otherwise
(coreboot-derived patches follow their upstream headers; Dell binaries and
schematics are not in this repo — they live in the local/S3 gold archive).

## Provenance

Originated as a claude.ai handoff (Opus 5.5, 2026-12-14), digested into this
structure 2026-12-28. BIOS files fetched 2026-12-14 from downloads.dell.com
(+ Wayback-recovered FOLDER URLs); hashes in `archive/bios/SHA256SUMS`.
coreboot build tree is not in this repo — re-clone into a path without
spaces (e.g. `~/e6510-build/coreboot`) and apply `coreboot-patches/` in order.
