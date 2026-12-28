# ME 6 configuration plan for E6x10 coreboot (e65-th5, 2026-12-14 — dry, untested)

## Why it matters
EC gets CPU/PCH temps **only** from PCH SMLink1 thermal reporting (block read 0x9A cmd 0x40), which ME firmware
produces on Ibex Peak. On read failure the EC zero-fills → 0 °C → fan minimum, no EC throttle/shutdown.
See EC-FINDINGS.md (e65-fbi).

## ME 6.2.0.1022 layout (PFS entry 04, `tools/me6.py`; re-verified 2026-12-28 against A17's 6.2.61.3535 — identical module sets/partitions)
| partition | modules |
|---|---|
| FTPR (@0x23A0) | BUP VE_FW_NAND KERNEL POLICY VENOM HOSTCOMM RSA CLS **TDT** |
| 2nd code partition, NFTP (@0xC23A0) | MPC **QST** SESSMGR utilities NET_STACK tls eac wlan wlan_ucode CONF_STACK admin_cm secio IPT Pavp **ICC** (15 modules — full inventory via Unhuffme 2026-12-28; `tools/me6.py` only lists the first 7 names) |
Also shipped: **ME 6.0.21.1188 Ignition** images (entries 02/03: FAD0, NFTP, FTPR, FAD1, IGRT; BUP/ROMP/IGRT_BUP).

me_cleaner (gen2) default: keep FTPR only and strip it to ROMP+BUP → no kernel, no thermal reporting.
`-w NFTP` keeps QST's partition but the stripped FTPR can't load it. `-k` keeps FTPR modules but drops NFTP (QST).

## Candidate configurations, in test order
1. **Stock ME 6.2 region** (baseline; use 6.2.61.3535 from A17). Expected: thermal reporting works. Non-free, full ME.
2. **me_cleaner -k** (FTPR intact incl. KERNEL/POLICY/TDT, NFTP removed). Question: is SMLink thermal
   reporting a kernel/policy service or a QST (NFTP) service? If 2 works → much smaller ME, no AMT/QST.
3. **me_cleaner -k -w NFTP** — drop only data partitions/AMT config. Fallback if 2 fails because of QST.
4. **ME 6.0 Ignition** (entries 02/03 rebuilt into a region). Redistributable, minimal; check whether
   Ignition serves thermal reporting at all (Libreboot/X201 evidence suggests the X201 failure was with
   me_cleaner'd *full* ME 6; Ignition on X201 untested here).
5. **Fully neutered ME + host-side fan control** (no ME dependency):
   EC mailbox (I/O 0x910/0x911) **cmd 0xFA sub 4 = disable EC auto fan loop** (sub 3 re-enables),
   then **cmd 0x2E** fan index 0, sub 1, level 131 + 16-bit RPM (or levels 0/1/2 = off/2500/4900 RPM).
   Governor in coreboot SMM (periodic SMI) or OS daemon reading CPU temp from IA32_THERM_STATUS/
   IA32_PACKAGE_THERM_STATUS (DTS, needs no ME). Must fail safe (e.g. EC auto re-enabled / fixed 4900 RPM
   if governor dies). EC critical-shutdown will still see 0 °C → keep CPU THERMTRIP as last resort.

## Hardware test (when a unit is available)
Per config: flash ME region only (stock Dell BIOS otherwise), boot Linux, then
- `i2cdetect`/`i2cdump` not needed; observe EC: fan RPM via dell-smm-hwmon (`sensors`), CPU temp via coretemp.
- `stress-ng --cpu 0 --timeout 10m`; pass = fan ramps above 4000 RPM and CPU stays < ~90 °C.
- Optional proof: logic analyser/Pi on SMLink1 (PCH↔EC) to see 0x9A cmd 0x40 ACK/NACK and data.
Record ME state with `intelmetool` and `MEInfo`-equivalent (HFS register 0xE8 of HECI 00:16.0).

## Module identification (e65-rn6 round 1, 2026-12-28)

Tooling: **Unhuffme v2.4.2** (http://io.netgarage.org/me/unhuffme-v2.4.2.tar.xz,
sha256 `96815239…cc`, GPL) built locally; Ibex Peak dictionaries (`dict_pch_1/2`)
match this chipset. Run on the A17 update image (entry 04): FTPR Huffman modules
BUP/KERNEL/POLICY hash-**MATCH**; LZMA modules dumped raw and decompressed with
`xz --format=lzma`. Decompressed modules retained locally in `derived/me-modules/`
(gitignored). Full NFTP inventory: MPC, QST, SESSMGR, utilities, NET_STACK, tls,
eac, wlan, wlan_ucode, CONF_STACK, admin_cm, secio, IPT, Pavp, ICC.

Evidence for who serves thermal reporting:
- **QST module** (48 KiB decompressed) exports `QstControlThread`, `QstWorkerThread`,
  `QstTimer`, config/params objects — and **`FscAccessSemaphore` / `FscEventFlagsGroup`**
  (FSC = fan-speed control). No other module has thermal/fan objects.
- **KERNEL (128 KiB) and POLICY (112 KiB)**: 945/915 strings, *zero* thermal/SMLink/
  PECI/fan matches. TDT/VENOM/HOSTCOMM are comms/crypto.

**Prediction (medium confidence):** QST (in NFTP) is the thermal-reporting/fan-control
service. Config 2 (`-k`, FTPR only) likely **fails** thermal; config 3 (`-k -w NFTP`,
keeps QST partition + intact FTPR kernel to load it) is the likely-working minimal
config. Definitive proof = disassemble QST (ARC core, load base 0x2047A000) tracing
PECI/SMLink register access, or the single hardware confirmation run (e65-z5l).

## Open questions resolvable without hardware
- QST disassembly (above) to confirm PECI/SMLink paths — feasible, ARC objdump via
  `tools/ec2elf.py`-style wrapping at the module load base.
