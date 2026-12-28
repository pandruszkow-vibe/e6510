# Host-side fan governor (ME-free fallback) — design, 2026-12-28 (dry, untested)

Status: design only. No code yet; prototype after the round-3 build
verification. Evidence base: `docs/EC-FINDINGS.md` (e65-0mx, e65-7of, e65-fbi).

## Why

With ME unable to serve PCH SMLink1 thermal reporting (0x9A cmd 0x40), the EC
zero-fills the report, reads 0 °C for every PCH-sourced sensor, and runs the
fan at minimum with no EC throttle/shutdown from CPU temp (EC-FINDINGS
e65-fbi). If coreboot ships a neutered ME (ME-PLAN config 5), the host must
own fan control or the machine is unsafe under load.

## Host interface (from EC disassembly, e65-0mx)

- Mailbox: host I/O **0x910 (index) / 0x911 (data)** (LPC LDN0; coreboot
  mec5035 uses index+0x10). EC writes command to FF_0110, args FF_0111..,
  replies FF_0112/0113.
- **Cmd 0xFA** (handler @0x13474), subcode in FF_0112:
  3 = EC auto fan **ON**, 4 = EC auto fan **OFF** (auto loop @0x1E4F8
  early-exits). 1/2 set/clear gp-142; 0xFF query.
- **Cmd 0x2E** (fan control, sub-dispatcher @0x13130): FF_0111 = fan index
  (must be 0), FF_0112 = sub: 0 get level, 1 set level (FF_0113 = level;
  131 = explicit RPM in FF_0114/15, 16-bit), 2 get RPM, 3 nominal table,
  4 tolerance/other, 0x10 raw regs. Levels: 0 off, 1 = 2500 RPM,
  2 = 4900 RPM, 131 = explicit RPM, other = auto.

## Design

Two placements considered:

1. **Coreboot SMM governor (recommended).** Periodic SMI (e.g. every 2 s
   via the SMI timer / periodic SMI in the bd82x6x handler) reads
   `IA32_PACKAGE_THERM_STATUS` (MSR 0x1B1, DTS — needs no ME) and applies a
   hysteresis table → cmd 0xFA/4 once at SMI init, then cmd 0x2E/131+RPM.
   Survives OS crashes; runs before the OS. Needs SMM-resident EC mailbox
   I/O (port I/O from SMM is fine) and care with SMI latency (few port
   writes + one MSR read per tick is cheap).
2. **OS daemon** (dell-smm-hwmon-like, via /dev/port or a small driver).
   Easier to tune/log, but dies with the OS and races the EC auto loop
   unless 0xFA/4 sticks — must verify the flag persists (check flag
   handling @0x132E4, noted open in EC-FINDINGS).

Control law (initial, to tune on hardware): temp→RPM table with hysteresis,
e.g. ≤50 °C → 2500 (level 1 floor, never 0 in S0), 65 °C → 3200,
75 °C → 4000, 85 °C → 4900 (level 2), ≥95 °C → max + log. Rate-limit
changes (≥1 s between writes), ignore DTS-invalid readings (read valid
bit; on invalid → force 4900).

## Fail-safe analysis

- Governor death with EC auto disabled = fan stuck at last RPM. Worst case
  (dies at 2500 under load) overheats. Mitigations: SMM placement (dies
  only with the machine), + a watchdog: EC auto re-enable is host-commanded
  only, so add an SMM heartbeat that forces 4900 if two consecutive ticks
  miss. Accept remaining risk only if ME-free config is chosen knowingly.
- EC critical-shutdown still sees 0 °C (PCH sensors) — CPU THERMTRIP
  remains last-resort hardware protection. Documented limitation.
- On S3/S5 transitions the EC re-sequences power itself; governor must
  re-assert 0xFA/4 + level after resume (SMM resume path) — verify on
  hardware whether EC auto resets across S3.

## Test plan (hardware, with ME-PLAN config 5)

Stock BIOS + EC auto OFF + governor at fixed levels → stress-ng, log RPM
(cmd 0x2E sub 2) vs coretemp; then governor table; then kill governor
mid-stress and observe fail-safe. Compare against stock-ME baseline
(e65-z5l matrix).

## Open questions

- Does cmd 0xFA/4 persist across S3/S5 and EC resets? **Answered 2026-12-28
  (EC-FINDINGS e65-esu):** `[gp,-225]` is written only by 0xFA sub3/sub4 — EC never
  re-enables auto by itself; persists across S3 until host clears it or EC resets.
  (S5/EC-reset clearing is by RAM re-init; governor should re-assert after resume.)
- Exact RPM→TACH semantics at level 131 (EC-FINDINGS: count=0x3C00000/rpm,
  <1000 stops) — governor floor must stay ≥1000 or use level 1.
- SMI timer availability/period on bd82x6x with our SMM setup (TSR builds
  never install SMM; flash builds use stock coreboot SMM).
