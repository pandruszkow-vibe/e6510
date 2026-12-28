# E6510 EC firmware (MEC50xx) — static analysis, 2026-12-14

Image: `derived/extracted/e6510a10/01_48f33d3e_AN10.10.0.0.data` (224 KiB). Full listing: `derived/ec-listing/ec-e6510a10.s`.
Reproduce: `tools/ec2elf.py` + arc-elf32 binutils 2.43 (build recipe in the tool's docstring).

## CPU / layout
- **ARCompact, little-endian, ARC600-class** (MEC50xx = ARC625D family). Disassembles cleanly at base 0.
- Reset: sets SP from 0x800458, GP=0x800100, `j 0x6d0`. RAM at 0x800000+.
- 0x00000–0x1FFFF main app; 0x20000+ second header (`040B 08/12/11 18221M`), flash-update/debug strings
  (smb_xfer, acpi_init, "- EC FLASH UPDATE -") referenced from main code, so one linked image.
- `0xF08C00` (written via `0xF08B20+224`) is a POST/checkpoint byte in the SMBus driver.

## Peripheral map
MEC1609 (public datasheet DS00002485A, same ARC625D lineage) map partly applies:
LPC LDN at `FF_3000h` matches; EC-only window `F0_xxxx`. Observed blocks: `F0_1400/1480` (BC-Link master,
heavily used — companion chip), `F0_1800`/`F0_1880` (SMBus controllers 0/1), `F0_C4xx–C7xx` (GPIO),
`F0_C8xx/CCxx/CD00` (PCR, VBAT), `FF_0xxx` (8042/ACPI EC channels).
**No access to the MEC1609 PECI block (F0_6400) nor PWM (F0_58xx) / TACH (F0_60xx)** — EC does not appear
to speak PECI itself.

## SMBus
Driver at 0x1D07C–0x1DD70: PCF8584-style byte engine (0xC5 START, 0x45/0xC3 STOP).
`smb_xfer(buf, wlen, rbuf, rlen)` @0x1DA9C, buf[0] = 8-bit slave address.
Address→controller/port routing @0x1D07C (controller 0 = 0xF01800, port written at +0x28):

| port | 8-bit addresses (7-bit) | likely device |
|---|---|---|
| 0 | 0x34, 0x48, 0x59, 0x72 | misc |
| 1 | 0x18, 0x20, 0x58 (0x2C), 0x90 (0x48), 0xE0 (0x70) | dock / sensors / mux |
| 2 | 0x16 (0x0B) | Smart Battery |
| 3 | **0x9A (0x4D)** | **PCH SMLink1** |
| 4 | 0xA4 (0x52) | EEPROM |
| 6 | 0x12 (0x09) | Smart Battery Charger (cmds 0x14/0x15/0x3F seen) |
| 7 | 0xD2 (0x69) | clock generator |
| ctrl 1 (0xF01880) | 0x30 (0x18) | — |

## KEY: CPU thermal input comes from the PCH (ME-dependent)
@0xEE9C (state == 3, i.e. S0): **SMBus block read, slave 0x9A, command 0x40, 0x15 bytes** → buffer 0x8008A8.
This is the Intel 5-series PCH *Thermal Reporting over SMLink1* block read (count + 20 bytes):
- data[9] = sequence number (checked for change),
- data[10..13] = 32-bit CPU energy counter, differenced over a 950–1050 ms window → CPU power (gp+55*2),
- data[1..4] copied into the EC temperature table by the sensor dispatcher @0x1E628 (other sensors come via
  BC-Link 0xF01480).

On Ibex Peak this thermal reporting (PCH reading CPU temp over PECI, energy, PCH/DIMM temps) is produced
by **ME firmware** (QST/thermal apps). Present in E6510 A05, E6510 A10 and E6410 A10 EC images.

**Conclusion:** the EC almost certainly relies on ME-provided thermal data for CPU temperature → fan curve.
A me_cleaner'd ME 6 (ROMP+BUP only) is expected to reproduce the Libreboot X201 fan failure on E6x10.
Plan for full (or QST/thermal-whitelisted) ME. Not yet verified on hardware.

## Open
- (resolved below: fan path, failure behaviour, mailbox, CPU_OK)
- `cpu_ok` / DRAM reset gate GPIO still to trace (GPIO block F0_C4xx–C7xx; strings PLTRST_DELAY#, nBKLGT_DET @0x14302/0x14338).

## e65-fbi — what happens when the PCH thermal read fails (2026-12-14)
- Read @0xEE9C runs only in power state gp-130 == 3 (S0). On SMBus error (`gp+100` set) it **memsets the
  21-byte report buffer to 0** (@0xEEBA → memset 0x18A10). No retry counter, no "sensor invalid" flag.
- Sensor dispatcher @0x1E584: per-sensor descriptor ptr at `0x800830[i]`, byte 1 = source type.
  Types 0x15/0x16/0x17/0x18 copy PCH report bytes (data[1], data[3] gated on data[2] bit0, data[4], …)
  into the temperature slot `0x800830+36+9*i`; other types read a register of the BC-Link fan/thermal chip.
- Per-tick thermal task @0x1E6E4: read sensors → read chip regs 0x23/0x21/0x0E → zone calc @0x1EACC →
  **fan = max(zone RPM requests)** @0x1E4F8 → throttle steps @0x1E7CC (hysteresis on desc+0x1C thresholds).
- Fan floor in auto mode is 0 unless flag `0x800717`/config flag → 3600 RPM.
- Critical shutdown @0x1E70C: temp ≥ descriptor limit (desc+35) for 3000 ms → shutdown event 0x48.
- **No validity check anywhere.** A zeroed report reads as 0 °C for every PCH-sourced sensor (CPU/PCH/…).
  → CPU zone requests minimum RPM, EC throttling and EC critical shutdown never trigger from CPU temp.
  Fan only reacts to the non-PCH sensors (BC-Link chip diodes/thermistors). CPU's own PROCHOT/THERMTRIP
  remain the only protection.
- **Verdict:** with ME unable to serve thermal reporting, the E6x10 runs with fan at/near minimum under load
  — consistent with the X201 me_cleaner failure. Neutered ME is *unsafe*, not merely loud. (Static analysis;
  whether a cleaned ME NACKs or returns stale/zero data is untested — same outcome either way unless data is
  stale-but-plausible, and seq-number staleness is only used for the power calc.)

## e65-7of — fan output path
- Fan chip on **BC-Link channel 0xF01480** (BC-Link master block F0_1400 has channels at 0x1400/0x1480/0x1580).
  Read helper 0x5B4C(ch, reg), write helper 0x5BF8(ch, reg, val).
- Register usage matches an SMSC **EMC21xx-style RPM fan speed controller**:
  0x80 drive (init 0xC0), 0x81 (0xFF), 0x82/0x83 config (0xAB/0x34), 0x85 gain 0x19, 0x86 spin-up 0x10,
  0x87 step 0x66, 0x88 min drive 0xF5, **0x8B/0x8C TACH target lo/hi**, 0x8D/0x8E TACH reading.
  Temps read from 0x21/0x23/0x25, status 0x0E. Init @0x14B2C. Exact part number not identified (ID regs
  0xFC/0xFD are read on channel 0xF01400, a different BC-Link device).
- RPM→TACH: `count = 0x3C00000 / rpm` (rpm < 1000 → 0xFFF8 = stop) @0x14B98.
- Fixed targets: 4000 RPM on S0 entry/resume (@0x9994, @0xE908); 4600 RPM forced in a special mode (@0x7E8A).
- **Host fan interface** @0x13300 (mailbox, replies at FF_0112/0113): level 0→off, 1→2500, 2→4900 RPM,
  131→caller RPM, other→auto. This is the Dell SMM "set fan level" path; i8k/dell-smm-hwmon style.
  → coreboot/OS could drive the fan via the mailbox if ME thermal data is unavailable (needs SMI/mailbox
  protocol details — e65-0mx).

## e65-0mx — host mailbox command interface
- Mailbox = LPC LDN 0 (FF_0000 frame); host I/O 0x910 index / 0x911 data (coreboot mec5035.c: index+0x10).
  EC side: command byte FF_0110, args/results FF_0111.. (r15=0xFF01F8, offsets -232..).
- Dispatcher @0x8F00: codes 4..253 via jump table @0x8F70; ~150 codes implemented, 99 → default.
- All coreboot `mec5035` commands exist here with handlers: 0x1A mouse/TP, 0x2B radio, 0x3A ACPI, 0x3E power
  button to host, 0x60 mute, 0xBF enable CPU thermal throttle, 0xC2 CPU_OK → **existing EC driver usable as-is**.
- **0x2E = fan control** → sub-dispatcher @0x13130: arg1 (FF_0111) = fan index (must be 0), arg0 (FF_0112) = sub:
  0 get level (tach<3700 RPM → 1, else 2; 0 if stopped), 1 set level (FF_0113 level, FF_0114/15 RPM for 131),
  2 get RPM (16-bit), 3 nominal speed table @0x20EB4, 4 tolerance/other @0x1336C, 0x10 raw regs 0x81/0x8D.
  Levels: 0 off, 1 2500, 2 4900, 131 explicit RPM, other → auto.
- Implication: a coreboot SMI/ACPI or OS-side (dell-smm-hwmon-like) fan governor could force fan RPM via cmd 0x2E
  if ME thermal reporting is missing — mitigation path for a neutered ME (untested; auto loop may override on
  next tick unless level sticks — check flag handling in 0x132E4 before relying on it).
- **cmd 0xFA** (handler 0x13474) subcodes (FF_0112): 1/2 set/clear flag gp-142, **3 = EC auto fan ON**,
  **4 = EC auto fan OFF** (gp-225=1; auto loop @0x1E4F8 early-exits), 5–7 other, 0xFF query.
  → Host can fully own the fan: 0xFA/4 then 0x2E/1 level 131 + RPM.

## e65-esu round 1 (2026-12-28) — 0xFA persistence solved; sequencing mechanism

- **Persistence of auto-fan-off: SOLVED (static).** The disable flag `[gp,-225]`
  (gp=0x800100 → 0x80001F) has exactly two writers in the whole listing: cmd 0xFA
  sub3 @0x134D6 (clear + immediately calls per-tick task 0x1E6E4) and sub4 @0x134E2
  (set). No absolute-address (0x80001F) writes exist. The auto loop @0x1E500 reads it
  and exits if set. The 0xFF query @0x135A4 returns it as bit1 (bit0 = gp-142 flag).
  → The EC never re-enables auto fan by itself; the flag persists across S3 (EC RAM is
  alive in S3) until the host clears it or the EC resets. Caveat: computed-pointer
  writes not covered by the gp-relative/absolute searches.
- **Power sequencing is BC-Link steps, not internal GPIO toggles (in this path).**
  The state machine containing the CPU_OK block (func @0xD742) sets bits on the
  F01400 companion (channel code 2) regs 0x0B/0x0C/0x0D in state-specific orders with
  delays via 0x12F30, then polls status byte `[0xF0C8A4-156]` = 0xF0C808 bit1.
  Helper cluster: 0x111CC = read-bit, 0x11208 = RMW set/clear-bit, 0x11254/0x11284 =
  read/write halves, 0x80AC = packed channel decode (2→F01400, 3→F01580, 4→F01500).
- **GPIO102 (DDR_HVREF_RST_GATE) drive site: not yet found.** Internal-GPIO access in
  this firmware goes through base 0xF0C760 with scaled (`ld.as`/`st.as`) offsets —
  180 references, none in the D742 power-sequencing function. Pin→bank/offset mapping
  for GPIO102 within that bank is the remaining trace (candidates: S3-entry task or
  the 0xF0C760 accessor cluster). Bead stays open.

## e65-esu round 2 (2026-12-28) — GPIO102 hunt: init-static, never driven (subagent ses_d431a4bb7)

Bank layout deduced from the 180 `0xF0C760`-anchor references (`.as` offsets ×4):
GPCTRL = `0xF0C400+4·pin` (anchor-216), GPOUT = `0xF0C600+4·bank`,
GPIN = `0xF0C610+4·bank` (bank = pin/32, bit = pin%32; GPIN is read-only in code).
Init @0x2D84 (dup @0x188CC): masks GPOUT[0..3] from ROM tables, then writes
GPCTRL[pin] for valid pins (validator @0x2D48: 0–26, 32–49, 55, 64–90, 96–115).

For GPIO102 (bank3): **GPCTRL102 = 0x2000** — shared by pins 101–104, i.e. an
alt-function (HSPI/ECGP) mode, not plain GPIO output. All 66 direct GPOUT3 stores
RMW only bits 9,10,11,14,15 (pins 105–107, 110, 111); **bit6 (pin102) is never
touched after init** (init leaves it 0). No HSPI data-path code exists in the
firmware. Exhaustively searched: all 180 anchor refs, all computed-base accessor
sites, all GPCTRL stores, name-table usage.

**Conclusion:** E6510 EC firmware does *not* sequence `DDR_HVREF_RST_GATE` across
S-states — if the net is driven at all, it is static from init (level 0 after
init masking) or driven by the pin's alt-function counterpart. The earlier
hypothesis "EC sequences GPIO102 itself" is falsified for runtime behaviour;
treat as init-static pending hardware measurement (scope/logic probe on U36.A34).
For the coreboot port this strengthens patch 0004: nothing at runtime needs the
host to drive anything for this net either.

## e65-jts round 1 (2026-12-28) — sensor dispatcher mechanics; nominal table located

- Dispatcher @0x1E584: desc ptr = `[0x800830 + i*4]`; temp slot = `0x800830+36+3*i`.
  desc[1] = type: ≥0x19 → BC-Link path @0x1E660 (reg = desc[2], device 0xF01480);
  0x15–0x18 → PCH-report handlers @0x1E628/640/650 (bytes at 0x800830+122..125, i.e.
  report buffer @0x8008A8 +3±1, with the data[2]-bit0 variant at 0x1E628).
  Refines e65-fbi: slot stride is 3, not 9 (`+36+9*i` in earlier notes was
  descriptor-indexed differently — temp array is packed 3 bytes/sensor).
- Caller @0x1E694 loops i < `[gp,-67]` (= sensor count) over the dispatcher, then reads
  fan-chip regs 0x23/0x21/0x0E into gp-144/gp-229/gp-219. Next: zone calc @0x1EACC.
- Nominal-speed mailbox table @0x20EB4 (used by cmd 0x2E sub3 @0x13208): first entries
  (raw): `01 00 00 00 79 00 f7 00 35 05 06 17 5c 36 30 75 00 10 f0 00 11 80 10 f0 00 10 …`
  — contains 30000 (0x7530) at +14 (likely an RPM entry); exact stride/indexing to
  decode from the sub3 handler next round. Descriptor ROM table that populates
  0x800830 pointers still to find (init writers near 0x8C14/0x8C3A are candidates).
## e65-9ij — dell-flash-unlock static audit (2026-12-28): predicted SUPPORTED on E6510

Libreboot's `dell_flash_unlock.c` (in `testimg/build-src/dell-flash-unlock-src/`):
- Mailbox via **0x910/0x911** — matches this EC's LDN0 mailbox exactly.
- `ec_set_fdo()`: writes value **2** to EC reg index **0x12**, then sends cmd **0xB8**.
  (Source comment: 0 = query FDO status, 2 = enable for next boot, 3 = disable.)
- `wait_ec()` polls index 0 until the command register clears.

EC side (A10/A17 firmware, byte-identical EC): dispatcher jump table @0x8F70 entry for
0xB8 → handler **@0xA20A** (neighbours 0xB6/0xB7/0xB9/0xBA → no-op @0xA38C). Handler:
- arg = `[r15,-230]` = mailbox FF_0112 (host index 0x12 = EC reg +0x10 ✓)
- arg 0 → reply bit0 = bit6 of flag byte `[0x7FFFFC+5]` (0x800001)
- arg 2 → **set** bit6 of 0x800001 (FDO enable)
- arg 3 → **clear** bit6 (FDO disable)

Semantics match the tool exactly, including the query reply. The tool's other steps
(LPC GENDEC forwarding for 0x910, BIOS_CNTL write-enable) are PCH-generic Ibex Peak.
**Verdict: dell-flash-unlock will work on E6510/E6410 (high confidence, static).**
Residual: the actual unlock→power-cycle→flash sequence on hardware (testimg FLASHTOOLS
`unlock` entry, procedure in testimg/README.md). Note the FDO flag is the same byte
0x800001 bit6 touched by the CPU_OK pending logic @0xD9EC.

## e65-jts round 2 (2026-12-28) — full thermal tables extracted (subagent ses_d431a4bb8)

**Corrections to round 1:** `add3 rD,rB,rC` = `rB + (rC<<3)` in this listing, so the
runtime sensor stride is **9 bytes** (temp slot `0x800854+9*i`), not 3. And the
"nominal table" @0x20EB4 is a stub: byte0 = count 1, entry[0] = 0x00 → cmd 0x2E
sub3 replies `00 00` for fan 0 (the 30000 etc. belong to the adjacent GPIO
pin-config table @0x20EB8). If Dell SMM expects nonzero nominal RPM, this firmware
returns 0.

- **Descriptor struct (36 B, ROM @0x214E8 + 0x24*k, 25 records; pointer table
  @0x2186C, 24 entries / 6 groups):** +0 id (`00/11/33/43/52`), +1 source type
  (0x15–0x18 = PCH report, ≥0x19/other = BC-Link reg at +2, 5 = no-read),
  +4..+27 six zone entries {drop thr, rise thr, u16 RPM&0x3FFF}, +28 throttle
  period divisor (1 or 30; 0 = throttle step disabled), +29..+34 three
  throttle on/off pairs (equal in ROM = no hysteresis), +35 critical limit °C
  (0 = disabled; ≥limit for 3000 ticks → shutdown event 0x48).
- **Zone calc @0x1EACC:** zone = count of rise thresholds (desc+5+4z) ≤ temp;
  peak-hold at runtime+2 gated by `[gp,-207]`. `0x1EA7C(i)` returns zone entry
  clamped to 5. Fan RPM steps are **identical in every descriptor**:
  0 / 2400 / 2700 / 3100 / 3600 / 3600 (zone4 threshold is 127 everywhere, so
  3600 RPM is reached at the zone3 threshold; zone5 effectively unreachable).
  Fan = max over sensors (floor 3600 only under config-flag conditions).
- **Throttle step @0x1E7CC:** per-sensor runtime record 9 B {temp, zone, peak,
  pair1 state, pair1 debounce cap7, pair2 counter cap3, pair3 counter cap1,
  critical u16 timer}; runs when `tick % desc[+28] == 0`; aggregator @0x1E8F8
  maxes counters into gp-50/-48/-49/-47 and notifies on change.
- **Init @0x16800:** variant h1 = index of `[gp,-228]` in ROM bytes
  `[01,02,03]` @0x214D4 (0..2); h2 = BC-Link companion bit (packed 0x20505 via
  read-bit helper) (0/1). Sensor list = pointer-table group [0,+2,+1,+3] permuted
  entries, then 5 unconditional tail descriptors (RPM 0, sentinel thresholds —
  mailbox/ACPI retrieval only). Total 9 sensors (5 if `[gp,-104]==0` skips first 4).

Fan curves by variant group (rise thresholds °C z1/z2/z3/z4 → 2400/2700/3100/3600 RPM;
runtime order: type7/id00, type3/reg28, type2/reg27, 4th sensor):

| grp | type7 | reg28 | reg27 | 4th |
|---|---|---|---|---|
| 0/2 | 81/86/91/96 lim105 thr102 | 54/57/57/57 thr2=60 | 53/56/59/63 thr1=67 | PCH t17: 76/81/86/91 lim101 thr3=97 |
| 1 | 81/86/91/96 lim105 thr102 | 56/59/59/59 thr2=62 | 51/55/59/64 thr1=68 | reg29 t10: 68/71/74/77 lim105 thr1=81 thr3=83 |
| 3 | 76/81/86/91 lim105 thr97 | 57/60/60/60 thr2=63 | 52/57/62/67 thr1=72 | reg29 t10: 69/72/75/78 lim105 thr1=82 thr3=84 |
| 4 | 70/74/78/82 lim90 thr87 | 54/57/57/57 thr2=60 | 53/56/59/63 thr1=67 | PCH t17: 67/71/75/79 lim86 thr3=83 |
| 5 | 70/74/78/82 lim90 thr87 | 56/59/59/59 thr2=62 | 51/55/59/64 thr1=68 | reg29 t10: 68/71/74/77 lim105 thr1=81 thr3=83 |

(lim = critical limit; thr = throttle on-thresholds. Full 25-record dump in
subagent report ses_d431a4bb8; records 20–24 are RPM-0 sentinels.)

Open minor items: semantics of `[gp,-104]` (skip-first-4 gate), `[gp,-66]`,
`[gp,-207]` (peak-hold), `[gp,-228]` (variant source); type-7 sensors read
BC-Link reg 0 — what that returns as temperature is unclear.

## e65-idv — CPU_OK handshake / GPIO names
- Flag byte `0x800002` (0x7FFFFC+6) bit 3 = **"CPU_OK pending"**. Set @0xD9F4 during power-on sequencing
  (when bit 6 of 0x800001 set); cleared on power-down @0x17ECC and by **mailbox cmd 0xC2** (@0x9E0A, which also
  stores the 16-bit arg to gp+156).
- While pending (or config flag bit 2), @0xDA18 calls helper 0x11208 with packed arg 0x28500.
  **CORRECTION 2026-12-28 (e65-esu): 0x11208 is not a timer arm.** It is a BC-Link
  read-modify-write bit helper: packed = channel-code<<16 | reg<<8 | bit; 0x80AC maps
  channel code 2 → base 0xF01400, read via 0x5B4C, set/clear bit (arg2), write via 0x11284→0x5BF8.
  So 0x28500 = F01400-companion reg 0x85, bit 0, **cleared**. The "165120 watchdog" reading was wrong;
  whether a CPU_OK watchdog exists elsewhere is again open (cmd 0xC2 handler @0x9E0A cleared the
  pending bit unconditionally in the earlier trace).
- GPIO debug-name table @0x142C4 (index→string): 0 PLTRST_DELAY#, 1 LCD_TST, 2 RS600_1p8V, 4 nCB_HWSPND,
  5 nBKLGT_DET, 8 KB_VCORE_LOAD_LN, else UNKNOWN. ("RS600" = leftover from an AMD-platform codebase.)
- **DRAM reset gate: not identified statically.** No string names it; the GPIO block (F0_C4xx–C7xx) accesses
  are table-driven. Needs schematics (manualmachine.com "Dell E6410, E6510 Schematics") or a GPIO dump on
  hardware. Keep T410-derived DRAM_RESET_GATE_GPIO as a suspect in the Gerrit 76205 port.

## e65-idv UPDATE 2026-12-28 — DRAM reset gate identified from schematics: EC GPIO102

Schematic evidence (retained `archive/schematics/Dell_E6510_LA-5573P_schematics.pdf`, EC sheet p.40):
- Net **`DDR_HVREF_RST_GATE`** (pages 8, 13, 14, 40) is driven by **EC U36 pin A34 =
  GPIO102/HSPI_SCLK**. ECO history in the schematic: net originally added from U36.B36,
  later changed to U36.A34; Intel production-stuffing note (R67) and ECOs adding R1504
  pull-down on `DDR3_DRAMRST#_CPU`, C1888 on `PM_DRAMRST#`.
- The CPU memory-reset path is separate: Arrandale `SM_DRAMRST#` → `DDR3_DRAMRST#_CPU` →
  transistor Q199 (+R1469 option) → `DDR3_DRAMRST#` to the DIMM slots (pp.13/14).
  `DDR_HVREF_RST_GATE` gates the HVREF/reset transistor network at the DIMMs.

Coreboot side (upstream tree, 2026-12-28):
- `southbridge/intel/bd82x6x/smihandler.c: southbridge_gate_memory_reset()` drives a
  **PCH** GPIO low in the S3 path (called from `southbridge/intel/common/smihandler.c`):
  "Intel reference designs all use GPIO 60" — Lenovo T410 overrides to 10, Dell
  snb_ivb_latitude uses 60. Upstream `ec/dell/mec5035` has **no GPIO API at all**.
- On E6510 the gate net is EC-driven (GPIO102), with no PCH GPIO on it. The WIP port's
  `DRAM_RESET_GATE_GPIO default 10` (copied from T410) is therefore wrong twice: wrong
  chip (PCH GPIO10 is the Ibex Peak `OC6#/GPIO10` pin) and wrong number.

Working hypothesis: the EC sequences GPIO102 itself across S-state transitions (it owns
power sequencing — cf. CPU_OK watchdog above), so the host must not drive it. Remaining:
(1) trace GPIO102's group bit in the EC power-on/S3 sequence in the listing
(`derived/ec-listing/ec-e6510a10.s`, GPIO block F0_C4xx–C7xx is table-driven), or observe
it on hardware; (2) port fix — make `southbridge_gate_memory_reset` weak/overridable (or
point the Kconfig at a proven NC PCH GPIO) instead of driving GPIO10; (3) hardware confirm
via testimg dump/EC RAM (e65-4a3). Retained MEC1609 datasheet (16 pp summary) has no
GPIO register map, so (1) needs the listing↑ or a full datasheet.
