# Upstream coreboot status — snapshot 2026-12-14 (digested from the original handover 2026-12-28)

Checked 2026-12-14 against coreboot HEAD 54f66cdaf5 and the Gerrit REST API.
Update 2026-12-28: patches 0001–0003 still apply cleanly on HEAD 3c74bc4d
(2026-12-28) and `olddefconfig` passes for E6510; full build re-verification
in progress (crossgcc rebuild). The DRAM_RESET_GATE_GPIO=10 question from
76205 is resolved — see `EC-FINDINGS.md` e65-idv UPDATE (EC GPIO102).

- No Ironlake/Arrandale Dell board upstream. Only `lenovo/t410` (incl. X201
  variant) and `packardbell/ms2290` use `NORTHBRIDGE_INTEL_IRONLAKE`.
- Dell in tree: gm45_latitude (E6400), snb_ivb_latitude, haswell_latitude,
  haswell_mxm_precision, desktops. EC driver: `src/ec/dell/mec5035`
  (mouse/touchpad, cpu_ok, radio ctl, acpi enable, thermal-throttle allow;
  no GPIO API, no fan commands).
- Gerrit 76205 `[WIP] mb/dell: Add Latitude E6410 (Ironlake/Ibex Peak)` —
  Nicholas Chin, ported blind from logs (MEC5045 EC, based on T410). Tested
  once by a third party: **did not boot**. Status NEW/WIP, last activity
  2025-03-12 rebase, Jenkins build FAILS (fixed locally by our patch 0003).
  Unresolved there: "Need to check this value" (Kconfig),
  DRAM_RESET_GATE_GPIO=10 copied from T410.
- Gerrit 76488 `[WIP] Add Latitude E4310` — based on 76205, "Doesn't boot".
- Relevant open Ironlake work: 90587 util/autoport Ironlake/Ibex Peak
  support (Chin, 2025-12) — key enabler, cherry-picked in patch 0002;
  89559 nb/ironlake chipset.cb; 94791 CMOS→devicetree; 95201 libgfxinit
  Ironlake LVDS presence-strap fix (libgfxinit patches belong on
  review.sourcearcade.org).
- No change mentions E6510.
- dell-flash-unlock (util/dell-flash-unlock in coreboot/libreboot)
  confirmed on E6410 and E4310; E6510 not listed but same EC family → very
  likely works (unverified; testimg flashtools image carries it).

## Hard constraints

- **CPU**: coreboot `cpu/intel/model_2065x` matches Arrandale only
  (CPUID 0x20650–0x20655). E6510 also shipped with **Clarksfield**
  quad-cores (i7-720QM/820QM/840QM/920XM/940XM, CPUID 0x106Ex): NO support
  anywhere in coreboot (no model_106ex; ironlake raminit drives the
  Arrandale QPI→GMCH link in `quickpath.c`, Clarksfield has on-die IMC/PCIe).
  Clarksfield = new silicon port, not realistic. Clarksfield units are
  NVS-only (no iGPU) — target Arrandale/UMA units.
- **Raminit** (`nb/intel/ironlake/raminit.c`, ~3600 lines RE'd MRC): DDR3
  only, ≤2 ranks, x8/x16, unbuffered; chipset max 8 GB. Several `die()`
  paths on timing discovery.
- **ME 6 neutering**: Libreboot dropped X201 (Jan 2024) because fan
  control fails with a me_cleaner'd ME 6; ME 7+ unaffected. Also on X201
  me_cleaner made SATA/USB vanish until `-w EFFS`. For E6x10 the mechanism
  is now proven worse (EC zero-fills thermal data → fan minimum): see
  `EC-FINDINGS.md` e65-fbi and `ME-PLAN.md`.
- **libgfxinit** supports Arrandale (Ironlake gen) — fine for UMA boards.
  Panel is eDP (see `VBT-FINDINGS.md`); Ironlake eDP is less exercised
  than LVDS.
