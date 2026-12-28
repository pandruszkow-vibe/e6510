# Findings from the Dell BIOS images (digested from the original handover 2026-12-28)

PFS v1 layout of E6510 A10 (identical structure for E6410 A10 and E6510 A05).
Per-release versions/hashes: `RELEASES.md`.

| # | content |
|---|---|
| 00 | 4 MiB system BIOS region only (no IFD/GbE; a `5AA5F00F` hit at 0x390b70 is a false positive inside flasher x86 code) |
| 01 | 224 KiB **EC firmware** (SMSC MEC50xx), project strings 040B / 18221M / Roush-I / Foose-I, build 08/12/11 (A05: 07/28/10). Has "- EC FLASH UPDATE -", SMBus master routines (smb_xfer, smb_quick_cmd), battery vendor table, acpi_init, GPIO names (PLTRST_DELAY#, nBKLGT_DET…). No fan/temp strings. |
| 02/03 | ME 6.0.21.1188 Ignition staging images ($FPT: FAD0, NFTP, FTPR, FAD1, IGRT; modules BUP / ROMP / IGRT_BUP) used during ME updates — NOT the factory ME region layout |
| 04 | **ME 6.2.0.1022** full update (A05: 6.1.2.1052; A17: 6.2.61.3535, same module layout). Modules: UPDATE BUP VE_FW_NAND KERNEL POLICY VENOM HOSTCOMM RSA CLS TDT MPC **QST** SESSMGR NET_STACK CONF_STACK IPT **ICC** |
| 05-07 | Intel VBIOS 8086:0046 ×3 with VBTs (carve with `tools/vbt.py`) |
| 08 | NVIDIA VBIOS 10de:0a6c, GT218 "margaux7", 70.18.53.01.07 (NVS 3100M) |
| 09 | Intel RAID OROM 9.5.6.1003 |
| 10 | DeviceVM (Latitude ON) loader |
| 11-13 | metadata (`SystemName=Latitude E6510;Version=A010;Model=040B`) |

Key conclusions:

1. **QST (Quiet System Technology) lives in ME 6.2.** me_cleaner (gen2)
   keeps only ROMP+BUP → QST/thermal reporting gone. Strong candidate
   explanation for the X201 fan failure. Unproven for Dell at handover
   time. **Update 2026-12-28: proven for Dell and worse than loud** — the
   EC reads CPU/PCH temps *only* via PCH SMLink1 thermal reporting
   (ME-produced); on read failure it zero-fills → 0 °C → fan minimum, no
   EC throttle/shutdown. Neutered ME is unsafe. See `EC-FINDINGS.md`
   (e65-fbi) and `ME-PLAN.md`.
2. **E6410 and E6510 share** identical ME, Ignition images, RAID,
   DeviceVM; EC firmware differs in hash but same codebase/IDs. One port
   tree (`ironlake_latitude` with variants) is the right structure
   (ADR #3 in `../adr/INDEX.md`).
3. VBIOS build notes: Margaux = E6510, Rothschild/Fonseca = E6410. Notes
   say **"port A for eDP"** (CPU eDP, not LVDS) and there is a
   **"SwGfx Margaux"** (switchable graphics) variant — contradicts
   "non-switchable" marketing. Panel interface RESOLVED 2026-12-28
   (e65-nqb): eDP, 2-lane — Dell VBIOS build strings ("port A for eDP" in
   all entry-05 ROMs), full VBT sweep, and the LA-5573P/LA-5471P
   schematics (retained in `archive/schematics/`) all agree; stock VBT
   child type INT_LFP/dvo4 is non-discriminating on BDB152–163. Keep WIP
   `PANEL_PORT_DP_A` + libgfxinit `eDP` pending `inteltool -g`
   PP_CONTROL confirmation from the dump image (e65-4a3). See
   `VBT-FINDINGS.md`. libgfxinit Ironlake eDP is less exercised than LVDS.
4. NVIDIA VBIOS is obtainable from Dell's image → NVS boards can run it
   as an option ROM (non-libre).
5. Flash size / region layout — schematic-researched 2026-12-28 (e65-97y):
   LA‑5571P/LA‑5573P p.15 shows **two** SPI flash sites sharing the PCH SPI
   bus on separate selects: U12 = W25Q64BV (64 Mbit) on PCH_SPI_CS0#,
   U13 = W25Q32BV (32 Mbit) on PCH_SPI_CS1# (ECO 11/05/2009: "U13 change
   from W25X32 to W25Q32"). By elimination the main BIOS flash is the
   64 Mbit (8 MiB) part — the 4 MiB BIOS region + ME cannot fit a 4 MiB
   chip — and the 32 Mbit site is most likely the EC firmware store.
   **Our flash ROMs' 12 MiB size assumption (WIP `BOARD_ROMSIZE_KB_12288`)
   is therefore suspect** — the flashtools size==chip guard protects
   against writing them, and the dump run's flash READ (JEDEC) settles
   it definitively. Populated option per board rev still needs the chip
   marking photo (e65-97y stays open for that).

## Dell BIOS region decompression (e65-3tp, 2026-12-28)

Tooling: Python `uefi-firmware` parser (`pip install uefi-firmware`,
AutoParser) on entry 00 (E6510 A17). Structure: three FFS1 volumes
(0x20000 ×2 + main 0x340000); the main volume nests a DXE FV via
`DELL_FV_MAINNESTED_GUID` (ae717c2f…) with an LZMA compression section
→ 16 MiB decompressed FV (252 blocks). Extract preserved locally in
`derived/bios-extract/` (gitignored): DSDT AML+DSL, Azalia verb module.

- **DSDT** (file 11d8ac35… in nested FV): genuine ACPI table
  (`INT430SYS`, INTL 20060708, 42695 bytes), decompiles cleanly with
  `iasl -d` → 367 KB DSL. Root-bridge routing: `_PRT` delegates to
  `PR00` (PIC: LNKA–D…) / `AR00` (APIC: GSI 0x10–0x13…), 0x25 = 37
  entries each (DSL lines 498/796); per-bridge `_PRT` methods also
  branch on CPUID via `PNHM` (0x106E0/0x106A0 = Clarksfield → AR80/PR80
  tables). WIP port `devicetree.cb` has no explicit `pirq` entries —
  full _PRT compare belongs to the hardware-autoport phase (e65-91h).
- **Azalia verb table** (module a0d7e505…, `section1.pe` @0xF3C): header
  dwords `[111d76d5,0,0]×2, [80862804,0,0], [111d7605,0,0]×2` (vendor/
  subsystem fields zeroed, patched at runtime), then pin-config verbs
  (0x71C–0x71F per nid). Decoded configs **match WIP `hda_verb.c`
  exactly on all 13 pins**: codec 0x0a=04a11020, 0x0b=0421101f,
  0x0c=400000f0, 0x0d=90170110, 0x0e=23011050, 0x0f=23a1102e,
  0x10/0x11/0x1f/0x20=400000f0; HDMI (80862804) 0x04=18560010,
  0x05=18560020, 0x06=18560030. → The copied-from-E6410 verb table is
  Dell's own E6510 table. e65-91h HDA part closed dry.
