# Architecture Decision Records — index

Decision records for the E6510/E6410 coreboot port. New records go here as
`NNNN-short-title.md` (context / decision / consequences / status+date);
the detailed evidence stays in `../docs/`, this directory is the index of
what was decided and why.

| # | Decision | Status | Evidence |
|---|---|---|---|
| 1 | Internal panel is eDP (2-lane), not LVDS; keep WIP `PANEL_PORT_DP_A` + libgfxinit `eDP` pending inteltool PP_CONTROL confirmation | Accepted (dry), 2026-12-28 | `../docs/VBT-FINDINGS.md` UPDATE 2026-12-28; schematics in `../archive/schematics/` |
| 2 | Do not neuter ME 6 (EC fan/thermal depends on PCH SMLink1 thermal reporting produced by ME); rank stock / whitelisted configs, host fan governor as fallback | Accepted (dry), 2026-12-14 | `../docs/EC-FINDINGS.md` (e65-fbi), `../docs/ME-PLAN.md` |
| 3 | One port tree `dell/ironlake_latitude` with e6410/e6510 variants (shared EC/ME codebase) | Accepted, 2026-12-14 | `coreboot-patches/0003-*.patch`, `../README.md` |
| 4 | Directory layout: `archive/` gold originals, `derived/` derivation/decompilation outputs, `docs/` derived documentation, `log/` work logs, `adr/` decisions; source (`tools/`, `coreboot-patches/`, `testimg/`) stays at repo root | Accepted, 2026-12-28 | `../README.md` layout |
