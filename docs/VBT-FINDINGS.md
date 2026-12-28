# VBT / panel findings (2026-12-14) — `tools/vbt.py`, carved `derived/extracted/*/*.vbt`

All Intel VBIOS entries (05/06/07; E6410 entry 07 is the RAID OROM, no VBT) carry `$VBT IRONLAKE-MOBILE`,
BDB 152/155/161.

| VBIOS | LFP child | LFP device type | external children | panel_type |
|---|---|---|---|---|
| 05 (33.14) | handle 0x08 | **0x1022 = INT_LFP / LVDS** | DP-B, DP-C, (DP-D on E6510) | 5 |
| 06 (33.24/33.26) | handle 0x08 | 0x1022 LVDS | DP-B, DP-C, (DP-D on E6510) | 6 (E6510) / 5 (E6410) |
| 07 (33.12, E6510 only) | handle 0x08, dvo_port=D | 0x1022 LVDS | DP-B, DP-C only | 5 |

- **Internal panel is LVDS in every VBT** (not eDP type 0x1806). The "port A for eDP" build note is the
  generic Intel template text; block 27 (eDP) exists in all VBTs, as Intel's template always includes it.
  → write `gma-mainboard.ads` with `LVDS` as the internal port (same as lenovo/t410). Schematic check would
  still be nice but is no longer blocking.
- External ports: DP-B (DDC pin 5, AUX 0x10) and DP-C (pin 4, AUX 0x20) on both models. DP-D (pin 6, AUX 0x30)
  only on E6510 VBIOSes 05/06 (the E6510 has a real DisplayPort connector on the chassis; dock DPs are B/C, likely).
- VBIOS 07 drops DP-D and puts LFP dvo_port=D: likely the "SwGfx" (switchable graphics) variant where port D
  is routed to the NVIDIA mux; not relevant for UMA coreboot.
- Multiple panel_type values (5/6) → panel timing comes from EDID in practice; libgfxinit reads EDID anyway.

## CORRECTION (later, 2026-12-14) — panel is most likely **eDP on CPU port A**, not LVDS
- Gerrit 76205 (E6410 WIP, written from real-machine logs) sets `gpu_panel_port_select = PANEL_PORT_DP_A`
  and libgfxinit port `eDP`; its `data.vbt` (BDB 163, "Calpella VBIOS 2120v28 Rothschild/Fonseca UMA-only")
  is newer than any VBT in the Dell packages (152/155/161).
- VBT driver-features `lvds_config` (block 12) = 0 in *all* VBTs incl. that one → not informative.
- The child-device type 0x1022 that I read as "LVDS" is the generic INT_LFP type that old (pre-BDB 165ish)
  Ironlake VBTs also use for eDP; my dvo_port decoding for those old child structs is unreliable.
- Weight of evidence (register-dump-derived WIP config + VBIOS build note "port A for eDP"): **eDP on DP-A**.
  Keep the WIP setting. Still worth confirming with schematics or `inteltool -g` on hardware.
## e65-nay update (2026-12-28) — chassis DP is PCH DP-B: patch 0005 adds DP1

Schematic routing (LA-5571P p.25–26 and LA‑5471P equivalent): PCH **DP‑B** →
DP119 repeater ("DPB Repeater for MB DP") → chassis DisplayPort
(MOLEX_105088‑0001); PCH **DP‑C and DP‑D** → AUX/DDC switches to E‑Dock.
libgfxinit Ironlake mapping (`hw-gfx-gma-config_helpers.adb`):
DP1→PCH_DP_B, DP2→PCH_DP_C, DP3→PCH_DP_D. The WIP shared ads enabled only
DP2+DP3 — so the chassis DP would **never** have been driven on either
variant (the WIP author's "DP2 muxed chassis/dock" comment was wrong).
Patch 0005 moves `gma-mainboard.ads` per‑variant and puts DP1 first in
both; libgfxinit builds rc=0 for e6510+e6410. Residual: verify external
chassis‑DP output on hardware (in e65-4a3 dump/TSR runs).

## e65-1mu (2026-12-28) — block-42 decode: template entries, no port discrimination

Entry-size-aware decode (fp entries are 32 bytes in BDB 163; pointers at
block 41, offsets from BDB start): all three pointer-table entries
(640x480 / 800x600 / 1024x768) have **identical register words** across
E6510/E6410 and across A10/A17 (`lvds=0xe1180/0x300`, PP on/off/cycle
words identical), i.e. they are Intel template entries — real panel
timing comes from EDID. Panel_type (5/6) does not select among them
(entries have no per-panel variation).

Byte-diff Dell E6410 A17 VBT vs WIP 76205 `data.vbt` (33 bytes): block 2
child-device changes (known: type/dvo/aux) plus block-42 changes at
block42+0x14a..0x17d (panel timing bitfield region beyond the pointer
entries) — consistent with autoport-synthesized timing for the author's
machine, not PP port-select registers.

**Verdict:** block 42 does not settle DP-A vs `DPD_` naming. eDP
signaling itself is already settled (build strings + schematics); the
coreboot `PANEL_PORT_DP_A` enum congruence remains for the
`inteltool -g` PP_CONTROL confirmation in the hardware dump (e65-4a3).

- e65-nqb reopened in spirit: verdict = eDP (likely), not LVDS.

## UPDATE 2026-12-28 (e65-nqb) — full sweep of all 32 extracted releases

Method: `tools/vbt.py` over every Intel VBIOS entry (05/06/07) in all
`derived/extracted/*` dirs (80 ROMs), build-string (`strings`) sweep of the same ROMs,
byte-compare of the two `data.vbt` blobs inside `coreboot-patches/0001` (WIP
76205) and `0003` (E6510 variant) against carved Dell VBTs. `tools/vbt.py`
enum labels were also corrected against Linux `intel_vbt_defs.h`
(`DEVICE_TYPE_*` 915+; `DVO_PORT_*` enum is BDB 155+: 4=LVDS, 7/8/9=DP-B/C/D,
10=DP-A; pre-155 `dvo_port` is legacy encoding — labels unreliable there).

Findings:

- **BDB versions by entry:** 05 always 152 (×32), 07 always 152 (×16, E6510
  only), 06 evolves 155 (×10) → 161 (×8) → 163 (×14). Earlier "BDB 163 is
  newer than anything in the Dell packages" was an artefact of sampling only
  A05/A10; BDB 163 ships in Dell packages from A11-onward entry 06.
- **Dell stock LFP child is always `type=0x1022 INT_LFP`**, `dvo_port=4`
  (LVDS under the 155+ enum), except E6510 entry 07 where `dvo_port=9`.
  Block 27 (eDP) present in all 80 VBTs; block 40 `panel_type` 5 (E6410) / 6
  (E6510) on entry 06.
- **Build strings (the discriminating evidence):** entry 05 in *every*
  release, both models — "Calpella VBIOS 1926 v10 for Margaux UMA-only,
  **port A for eDP**" / "…for Rothschild UMA, **Port A eDP**". Entry 07
  (E6510, all 16) — "1914 v0 SwGfx Margaux, **port D for eDP**/Dev3 off",
  matching its `dvo_port=9`. Entry 06 strings mention only DP alignment
  fixes, no panel port.
  → The stock VBT child record (`INT_LFP`, dvo 4/9) demonstrably does **not**
  encode the eDP routing Dell's own build notes describe; on Ironlake-M
  BDB 152–163 it is legacy/non-discriminating. FP-timing/PP register values
  (block 42) and hardware strapping carry the real configuration.
- **Patch VBTs verified:** `0003`'s E6510 `data.vbt` (4060 B, sha256
  `78ceb07c…4544`) is **byte-identical** to the carved Dell E6510 A17 entry 06
  VBT. The WIP 76205 E6410 `data.vbt` is Dell's BDB 163 VBT with only **33
  bytes changed** (blocks 1/2/42): LFP rewritten to `type=0x78c6 eDP,
  dvo_port=10 (DP-A), aux 0x40`, externals to `0x68c6 DP`. Blocks 27 and 40
  are identical to stock. So the WIP VBT is a patched stock VBT (consistent
  with autoport synthesis from the author's register logs), not an
  independent dump — but its devicetree/gma-mainboard eDP/DP-A setting and
  the block-42 register-value changes both come from his machine logs.

**Verdict (dry): internal panel = eDP (2-lane) for the UMA builds.**
Schematic confirmation (2026-12-28, via Chrome → ManualMachine full text of
the E6510 board schematic, Compal LA-5573P): block diagram shows an
"eDP CONN" and LCD fed "Through eDP Cable"; the LCD connector nets are
`EDP_LANE_P/N0`, `EDP_LANE_P/N1`, `MB_EDP_AUX±`, `DPD_GPU_EDP_HPD`,
`LCD_VCC`, `BL_PWM`, `LCD_SMBCLK/DATA` — i.e. a real 2-lane eDP link with
AUX and hotplug-detect (`LVDS_CBL_DET#` is a legacy net name on the same
connector). A design note on the GPU page reads "Intel request DDPB can
not support eDP" (panel is not on DP-B). The SwGfx entry-07 ROM's
"port D for eDP" routing is a different (switchable-graphics) build.
Keep the WIP `PANEL_PORT_DP_A` + `eDP` in `gma-mainboard.ads` for now.
One mapping remains to pin down on hardware: the schematic's
`DPD_GPU_EDP_HPD` net prefix vs coreboot's `PANEL_PORT_DP_A` enum and
entry 05's "port A for eDP" string. Definitive check = `inteltool -g`
PP_CONTROL panel-port-select + panel EDID from the testimg dump (e65-4a3).
The E6410 UMA schematic (LA-5471P) likewise routes the LCD over
`EDP_LANE_P/N0-1`, consistent with the WIP author's eDP reading of his
E6410 logs. Both PDFs are retained locally in `archive/schematics/` (see log/NOTES.md).
