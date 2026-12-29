# PCH GPIO audit vs schematic (e65-bl6 round 1, 2026-12-28)

Method: `tools/schematic_gpio.py` — `pdftohtml -xml` on LA‑5571P PCH pages
(15–19, 31), row-proximity association of `GPIO\d+` labels with same-row
net names. 72 PCH GPIO pins seen. Raw extraction:
`derived/bios-extract/schematic-gpio-la5571p.txt` (local-only).
Compared against WIP `variants/e6510/gpio.c` (byte-identical to e6410's).

## Verified matches (sample)

| GPIO | Schematic net/function | WIP gpio.c | Verdict |
|---|---|---|---|
| 0 | BMBUSY# → `SIO_EXT_SCI#` | GPIO input, `gpi0_routing=2` (SCI) | ✓ |
| 8 | `SIO_EXT_SMI#` | GPIO input, `gpi8_routing=1` (SMI) | ✓ |
| 9,10,14,40–43,59 | OC5/6/7/1/2/3/4/0# → `USB_OCn#` | all NATIVE | ✓ |
| 30 | `SIO_PWRBTN#_R` / ME_SUS_PWR_ACK | GPIO output HIGH | ✓ plausible (out to EC) |
| 58,75 | SML1CLK / SML1DATA | NATIVE | ✓ |
| 64,65,66 | CLKOUTFLEX0–2 | NATIVE | ✓ |
| 2–5 | PIRQE–H# | GPIO inputs (5 native) | ✓ plausible |
| 31 | ACPRESENT → `AC_PRESENT` | native (set1 gpio31 NATIVE) | ✓ |

## Candidate mismatches (arbitrate with dump inteltool GPIO regs, e65-4a3)

| GPIO | Schematic | WIP gpio.c | Suspicion |
|---|---|---|---|
| 13 | HDA_DOCK_RST# | GPIO **input** | Reset to dock audio should be output |
| 33 | HDA_DOCK_EN# | GPIO **input** | Enable should be output |
| 34 | STP_PCI# / GPIO34 | GPIO output LOW | Native STP_PCI# function if used |
| 49 | SATA5GP/TEMP_ALERT# → `TEMP_ALERT#` | GPIO **output** LOW | Alarm input; direction likely wrong |
| 53 | GNT2# / GPIO53 | GPIO input | Grant is an output to the device |
| 67 | CLKOUTFLEX3 / GPIO67 → `JETWAY_CLK1` nearby | GPIO output LOW | Native clock output if routed |

Caveat: WIP values came from autoport logs of a real E6410 (Dell BIOS
register state) — schematic *function* labels don't prove Dell BIOS used
the native function (unused pins are often left in GPIO mode). Treat the
above as questions for the dump comparison (e65-91h), not automatic fixes.

## Round 2 (2026-12-29): cleanup + LA‑5471P compare

Tool v2 takes nearest *net-like* token per side (uppercase `_`/`#` names;
balls/comrefs/values filtered). Raw: `derived/bios-extract/
schematic-gpio-la5571p-r2.txt` + `schematic-gpio-la5471p.txt` (local-only,
72 pins each). Label-level diff over PCH pages: only 7 of 72 differ, and
5 are cosmetic (`PCH_GPIOx` net naming on E6410; GPIO49 TEMP_ALERT# in
the E6510 pin label only — net is `TEMP_ALERT#` on both).

Real divergences:

| GPIO | E6510 (LA‑5571P) | E6410 (LA‑5471P) | WIP gpio.c (shared) | Action |
|---|---|---|---|---|
| 35 | plain `GPIO35`, no right-side net (unrouted?) | `SATACLKREQ# / GPIO35` | GPIO input | **Per-variant candidate:** E6410 pin may need native; arbitrate vs dump (but note WIP came from E6410 autoport = Dell BIOS left it GPIO-in — maybe Dell doesn't use CLKREQ either) |
| 28 | `ROUSH_PAID_TS_DET#` | `TOUCH_SCREEN_DET#` | GPIO input ✓ | None — same function (touchscreen detect), different net name |
| 24 | right net `RCIN#`/`SIO_RCIN#` | right net not captured (`GPIO`) | GPIO input | Candidate only; verify on schematic image/dump |

Everything else in the 24 net-only diffs is adjacent-column bleed
(USB D+/D− pairs, SATA lanes, display column near GPIO61/62, clock
column near GPIO42/43 whose OC3#/OC4# labels are identical). GPIO61
(SUS_STAT#) and GPIO62 (SUSCLK) labels identical both boards, WIP
native ✓.

## Remaining for bl6

- Cross-check all candidates (round-1 table + GPIO35/24) against dump
  `inteltool -g` GPIO_USE_SEL/DIR/LEVEL when e65-4a3 runs; then split
  per-variant gpio.c if divergences confirm.
- Visual spot-check GPIO24's net on the schematic page image (row
  association says `PCIE_MCARD1_DET#` left on both — possible bleed).
