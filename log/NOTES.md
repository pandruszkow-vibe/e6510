# E6510 working notes (running log, newest at bottom)

## 2026-12-14 — session 1 (Claude Code)

- Created this dir from the claude.ai handoff artifact (README + tools; `SHA256SUMS.txt` → `bios-SHA256SUMS`).
- Downloaded 10 BIOS exes from downloads.dell.com/bios/ (E6510/E6410 A05–A10, ~5.4 MB each); all sha256 OK.
- Regenerated `extracted/{e6510a10,e6510a05,e6410a10}` with dellexe.py + pfs1.py. VBTs not carved (no tool for it yet).
- Built arc-elf32 binutils 2.43 in scratchpad (needs `MAKEINFO=true`, `all-binutils` only; gprof unsupported). Deleted after.
- Gotchas: `objdump -b binary -m arc` prints only `.word`; wrapping via objcopy lost contents until
  `contents` flag added; e_flags must be 0x302 (ARC600). Replaced all that with `tools/ec2elf.py`.
- EC = ARCompact LE, base 0, RAM 0x800000. ARC objdump prints load/store offsets in **decimal**; `add3 a,b,c` = b+(c<<3).
- MEC1609 datasheet map partially matches (LPC LDN at FF_3000). Older chip uses 0x80-stride frames in places.
- Found SMBus driver via debug-string xrefs (smb_xfer @0x1DA9C), address→port router @0x1D07C.
- **Main result:** EC block-reads PCH SMLink1 thermal reporting (0x9A, cmd 0x40, 21 bytes) for CPU temp/energy →
  ME-dependent. No PECI/PWM/TACH block use. Same in E6510 A05 and E6410 A10. Details: `analysis/EC-FINDINGS.md`.
- Next: fan output path (BC-Link companion @F0_1480), failure path when 0x9A read fails (@0xEEBA), cpu_ok / DRAM reset GPIO.

## 2026-12-14 — to-do list moved to beads
- `bd init -p e65` in this dir (no git → no sync). 10 issues filed; `bd ready` shows 7 unblocked.
- Order: e65-fbi (EC failure path when 0x9A read fails) → e65-7of (fan output / BC-Link) → e65-th5 (ME whitelist test plan, blocked on fbi).
- Port work (e65-ch7) blocked on hardware logs (e65-4e1); panel check (e65-nqb) blocked on VBT carving (e65-kl3).

## 2026-12-14 — dry work (no hardware available)
- e65-fbi DONE: on PCH-read failure EC zeroes data, no validity check → CPU reads 0 °C → fan min, no EC
  throttle/shutdown from CPU temp. Neutered ME = unsafe. Details in analysis/EC-FINDINGS.md.
- e65-7of DONE: fan = EMC21xx-style RPM controller on BC-Link ch 0xF01480; host mailbox fan levels
  (0/2500/4900 RPM/custom/auto) @0x13300 — possible workaround path.
- Helper for range/xref dumps: small python over analysis/ec-e6510a10.s (no binutils needed).
- e65-0mx DONE: mailbox @0x910/0x911, ~150 cmds, all coreboot mec5035 cmds present; 0x2E fan cmd subcodes documented.
- e65-kl3 DONE: tools/vbt.py carves VBT + lists child devices; .vbt files written next to each VBIOS entry.
- e65-nqb DONE (from VBT): internal panel is LVDS (0x1022) in all VBTs; ext DP-B/C (+DP-D on E6510). See analysis/VBT-FINDINGS.md. **→ CORRECTED later: likely eDP on port A (see VBT-FINDINGS.md).**
- e65-c60 PARKED: A11–A17 not on downloads/ftp/dl.dell.com legacy /bios/ paths. Dell forums: E6510 at ≤A10
  **must flash A11 before later revs** ("You must upgrade to A11 before flashing to this BIOS") → A11 likely changes
  flash layout/EC/ME/descriptor; worth getting. Needs the JS Dell support page (driver IDs) — not done.
- e65-th5 DONE (dry): analysis/ME-PLAN.md — QST/ICC in NFTP, TDT/KERNEL in FTPR; 5 configs ranked; found
  EC cmd 0xFA sub 4 disables EC auto fan → host-side governor via 0x2E is a ME-free fallback.
- e65-idv PARTIAL: CPU_OK = clears pending bit 3 of 0x800002, disarms EC power-on watchdog; GPIO name table
  decoded. DRAM reset gate needs schematics/hardware → left open.
- Remaining open: e65-c60 (A11+ packages, needs Dell support page), e65-idv DRAM gate part, hardware issues
  e65-4e1, e65-z5l, port e65-ch7 (blocked on hardware).

## 2026-12-14 — later BIOS packages (via workstation Chrome, Dell support "Drivers & Downloads", keyword BIOS)
- Dell lists only the latest + a couple of old ones. Got:
  - `bios/Latitude_E6510_A17.exe` ← dl.dell.com/FOLDER04330177M/1/
  - `bios/Latitude_E6410_E6410ATG_A17.exe` ← dl.dell.com/FOLDER04330071M/1/
  - `bios/E6410P02.exe` ← dl.dell.com/bios/ (pre-release, EC dated 03/01/10, ME 6.0.4.1205)
  Hashes appended to bios/SHA256SUMS (+ bios-SHA256SUMS). A08, A11–A16 not on dl.dell.com/bios/ (both models).
- Extracted to `extracted/{e6510a17,e6410a17,e6410p02}`.
- **EC firmware A17 == A10 byte-identical** (both models). A17 changes: BIOS 10.17, ME **6.2.61.3535** (same
  module set, QST still in NFTP), Intel VBIOS 33.28. So the "must flash A11 first" gate is BIOS/ME-update
  related, not EC. → use A17's ME 6.2.61.3535 as the stock-ME baseline in ME-PLAN config 1.
- PCH thermal block read (0x9A/0x40) present in every EC incl. P02 → dependency is by design since launch.

## 2026-12-14 — Wayback CDX recovers the missing releases
- CDX query: `web.archive.org/cdx/search/cdx?url=downloads.dell.com/FOLDER&matchType=prefix&filter=original:.*(E6510%7CE6410).*(exe%7CEXE)&collapse=original`
  (IA was intermittently "Temporarily Offline" — retry loop needed; unencoded `|` in the regex made curl fail).
- Found **A11–A16 for both models** (FOLDER00179654M/E6410A11 … FOLDER01891553M/E6510A16), plus /bios/ A01, A03, A04, E6510P02.
  Still missing anywhere: **A08** (both). IA item `e-6510-p-02` / `drivers-dell-e-6510.7z` exist but weren't needed.
- Download: Dell live server first, fallback `web.archive.org/web/<ts>id_/<url>` (raw bytes).
- Got A01/A03/A04/A11–A16/P02 for both models (all live on Dell FOLDER URLs found via Wayback CDX). Table: analysis/RELEASES.md.

## 2026-12-14 — coreboot board port: build-tested (no hardware)
- Build tree in ~/e6510-build (coreboot Makefile refuses paths with spaces); deleted afterwards.
  bison/flex/acpica unpacked from .debs into the build tree (no system install). crossgcc-i386 built there.
- Base coreboot main 7d7dde85f0 (2026-12-14) + Gerrit 76205 ps4 + 90587 ps1: both cherry-pick cleanly.
- Control: lenovo/t410 builds fine on same tree → failures are E6410-specific.
- E6410 WIP failed (= Jenkins failure): iasl "PPCM does not exist" — DSDT lacked bd82x6x globalnvs.asl.
  Then duplicate \XHCI ("TBD: Remove") and missing AZALIA_USE_LEGACY_VERB_TABLE. Fixed all three.
- Restructured to `dell/ironlake_latitude` + variants e6410/e6510 (snb_ivb_latitude pattern). E6510: SSID 1028:040b,
  VBT from E6510 A17 VBIOS 06 (BDB 163, same generation as WIP's data.vbt). GPIO/HDA copied from E6410 (unverified).
- Both variants build (NO_GFX_INIT, no payload; libgfxinit untested — no GNAT). Patches + logs: `coreboot-patches/`.
- WIP port configures panel as eDP on DP-A (from real dumps) → corrected my VBT "LVDS" verdict.
- Remaining for a bootable port: real GPIO/HDA/SPD/IFD values from hardware (autoport, e65-4e1), DRAM reset gate,
  libgfxinit build with GNAT, payload.

## 2026-12-14 — bootable test images (testimg/)
- Alpine 3.21 (linux-lts 6.12) rootless build via apk.static + unshare chroots; coreboot utils built static (musl; own static libpci).
- Images: dump / thermal / tsr (same menu, different default). Telemetry → stick TELEMETRY/; readback.sh → telemetry/.
- QEMU-validated: dump end-to-end; TSR loop end-to-end with a qemu-q35 TSR build.
- TSR mechanism: syslinux mboot.c32 loads Multiboot ELF (shim + offline-relocated ramstage rmodule + RAM copy of coreboot.rom);
  coreboot patched (TSR_RAM_BOOT): CBFS from RAM, empty CBMEM, no CMOS/SPI writes, no SMM/SMI, VGA text console mirror; payload SeaBIOS;
  Linux detects bios_vendor=coreboot → posttsr telemetry.
- Dead ends: kexec (Alpine kernel has kexec_load_disabled=1 at boot; also x86_64 kexec-tools needs -c and no --args-none);
  64 MiB RAM-CBFS with Linux payload (cbfstool XIP romstage assert). Paths with spaces break coreboot make.
- 2026-12-15: added e6x10-flashtools image (backup default/unlock/flash/restore, guarded) + flash-roms/ (SeaBIOS+VBIOS+microcode). QEMU-checked guards only.

## 2026-12-28 — session 2 (dry work, no hardware)
- e65-nqb CLOSED (dry): full VBT sweep (80 ROMs / 32 releases) + build-string sweep + patch-VBT byte compares. Panel = eDP on DP-A (UMA); stock Dell VBT child INT_LFP/dvo4 is non-discriminating on BDB152–163 (entry05 strings say "port A for eDP" in all 32, entry07 "port D for eDP" in all 16). Patch 0003 E6510 data.vbt == carved Dell A17 VBT byte-identical; WIP 76205 data.vbt = stock BDB163 with 33 bytes patched (blocks 1/2/42). Hardware confirmation still via e65-4a3 dump (inteltool -g + EDID). Details: analysis/VBT-FINDINGS.md UPDATE 2026-12-28. Schematic check (Chrome → ManualMachine, E6510 LA-5573P full text): LCD is fed by a 2-lane eDP link (EDP_LANE0/1, MB_EDP_AUX±, DPD_GPU_EDP_HPD) — signaling confirmed; DP-A enum vs DPD_ net naming to be settled by inteltool -g PP_CONTROL in the e65-4a3 dump.
- Retained in `schematics/` (local archive, like bios/): `Dell_E6510_LA-5573P_schematics.pdf` (70 pp, sha256 89f22430…, via manuals.plus mirror) and `Dell_E6410_LA-5471P_schematics.pdf` (58 pp, sha256 0fb27fb3…, also manuals.plus; E6410 LCD likewise EDP_LANE0/1). ManualMachine's own download needs login/points; manuals.plus served both without an account, so no throwaway account was needed. Discrete LA-5472P: no mirror found, not fetched.
- 2026-12-28: took over github.com/pandruszkow-vibe/e6510 — this dir is now that repo (remote scaffold README replaced by the handoff README above; bios/, extracted/, schematics/, test-img ROMs/images and the EC listing stay local-only via .gitignore).
- tools/vbt.py: fixed enum labels vs Linux intel_vbt_defs.h (DP 0x68C6 / DP_DUAL_MODE 0x60D6 were swapped; PORTS was off-by-one below DP-B, missing HDMI-A; added pre-BDB155 legacy warning).
- Quality gates: bios/, testimg/images/, testimg/flash-roms/ SHA256SUMS all verify clean.
- README.md refreshed (release coverage A01–A17 except A08, extracted/ = 32 dirs, testimg/ in layout, next-step statuses).
- Note: `bd` lives at ~/.local/bin/bd (not on PATH in non-login shells). This dir is not a git repo, so beads runs without sync and the AGENTS.md git-push landing step does not apply here.
- 2026-12-28 (archive round): retained `Dell_E6410_LA-5472P_schematics.pdf` (66 pp, sha256 dbbd01a0…, via bioschematics → Google Drive mirror; EDP_LANE present ×4). LA-5574P appears not to exist as an E6510 board (LA-5573P is the single E6510 board with DIS/ASICS variants; LS-5574P is a platform code in LA-5472P's title block). A08 re-searched by exact filename (DDG) — still nothing anywhere; gap accepted as unobtainable.
- 2026-12-28 (restructure): separated `archive/` (gold), `derived/` (derivation/decompilation), `docs/` (derived documentation), `log/` (work logs), `adr/` (decisions) — see README layout + adr/INDEX.md #4. Old→new: bios/→archive/bios/, schematics/→archive/schematics/, extracted/→derived/extracted/, analysis/ec-e6510a10.s→derived/ec-listing/, analysis/*.md→docs/, NOTES.md→log/NOTES.md, coreboot-patches/build-*.log→log/. Historical entries above keep the paths as written at the time.
- The bd note above is superseded: this dir is now a git repo (github.com/pandruszkow-vibe/e6510); `bd` is still at ~/.local/bin/bd.
- 2026-12-28 (archive round complete): also retained in archive/manuals/ — Dell_E6510_service-manual.pdf (54 pp, sha256 4675e2a2…8484), Dell_E6410_service-manual.pdf (E6410/ATG, 52 pp, sha256 b9a60f09…ebd3; both via manuals.plus mirrors, direct dl.dell.com curls 403), MEC1609_datasheet_DS00002485A.pdf (16 pp, digi-electronics PDF). Boardview (.brd) files: only gated/points sites found (enginerys etc.) — accepted gap, schematic PDFs retained are the primary material. A08 confirmed unobtainable.
- 2026-12-28 (round 1, e65-idv): DRAM reset gate = EC GPIO102 (U36.A34, DDR_HVREF_RST_GATE) per LA-5573P p.40; WIP Kconfig value 10 (PCH OC6# pin, via bd82x6x S3 handler) is wrong — port fix identified (weak override / NC GPIO), EC-self-sequencing hypothesis logged. Details in docs/EC-FINDINGS.md. Bead left open for GPIO102 EC-sequence trace + port fix (round 3) + hardware confirm.
- 2026-12-28 (round 2, e65-91h audit): extracted patch gpio.c/hda_verb.c — E6510 gpio.c is byte-identical to E6410's; hda_verb.c differs only in subsystem ID (0x1028040a→040b, matches DMI 040B). Both schematics fit the identical codec part 92HD81B1B5NLGXUAX8 (LA-5573P codec sheet + LA-5471P), so the shared verb table (vendor 111d:76d5) is plausible; comment suffix "C5" is cosmetic. PCH-sheet native-function GPIO pin sets are identical on both boards (PDF p.18 both). Full net-level GPIO audit not feasible from schematic text extraction (layout columns interleave) — placeholder verification still needs autoport from the hardware dump (e65-4a3/e65-4e1). Bead stays open; GNAT/libgfxinit build goes to round 3.
- 2026-12-28 (rounds 4/5 docs + cleanup, while crossgcc builds): docs/FAN-GOVERNOR.md design (SMM governor via EC cmd 0xFA/4 + 0x2E/131; fail-safe analysis); ME-PLAN note: A17 ME 6.2.61.3535 module layout identical to 6.2.0.1022 (tools/me6.py verified). Doc sweep: no stale pre-restructure paths left in README/docs/adr/testimg (log/ history intentionally untouched); README S3-blocked section marked superseded.
- 2026-12-28 (round 3 build): canonical crossgcc rebuilt (i386-elf, GCC 15.2) + pinned IASL 20251212 via `make iasl` (system acpica 20250807 rejected by toolchain check). Patches 0001–0003 apply clean on HEAD 3c74bc4d; E6510 NO_GFX_INIT+SeaBIOS build rc=0 (12 MiB ROM) **with patch 0004 included**, now installed as coreboot-patches/0004-*.patch (weak ibexpeak/bd82x6x gate handlers + board smihandler w/ mec5035_acpi_enable). Build gotchas: CONFIG_VGA_BIOS_FILE must point at a staged copy of A17 entry-06 VBIOS (done in ~/e6510-build/vbios, Makefile `vbios` target); libgfxinit needs Ada in the CROSS compiler — host gnat-15 + versioned-tool shims (~/e6510-build/hostbin) + forced xgcc rebuild in progress.
- 2026-12-28: top-level Makefile (toolchain/clone/patches/config/build/build-gfx/bios/todos/dashboard; dashboard.html generated by tools/dashboard.py, gitignored — served on 127.0.0.1:8123 for viewing).
- 2026-12-28 (round 3 complete): libgfxinit builds rc=0 for BOTH variants on HEAD 3c74bc4d (Ada crossgcc: host gcc-15 needs gnat-15 + unversioned gnatmake/gnatbind shims in ~/e6510-build/hostbin; coreboot supplies its own --RTS libgnat, so no target libada install needed). Top-level `make toolchain` encodes this. GitHub: repo made public (user-approved; plan lacks private Pages), Pages enabled from gh-pages @554fcea (live https://pandruszkow-vibe.github.io/e6510/), repo metadata set (description, homepage=Pages URL, 8 topics). publish-pages.sh force-pushes the generated single-commit gh-pages branch.
- 2026-12-28 (dry-vs-hardware reclassification, docs/DRY-VS-HARDWARE.md): probes — schematics contain BOTH W25Q32 (4MiB) and W25Q64 (8MiB) footprints (BOM resolution needed, contradicts assumed 12MiB romsize until resolved); BIOS region compressed (no plaintext DSDT/verbs); VBT blocks 41/42 parse with 32-byte fp entries (template modes first). Verdict: EC GPIO102/0xFA/timer traces, EC thermal tables, flash BOM, VBT PP decode = fully dry; GPIO/HDA/autoport/ME-matrix prep/flash-unlock audit = mostly dry (hardware confirms); raminit decisions/thermal runs/TSR boot/SPI contents = genuinely hardware. Filed 8 dry beads: e65-esu, jts, bl6, 3tp, rn6, 97y + VBT-42 + flash-unlock audit; e65-4e1/91h/z5l/idv/4a3/cu8 notes re-scoped.
- 2026-12-28 (round e65-esu, EC listing): 0xFA persistence SOLVED — [gp,-225] written only by sub3/sub4, auto loop exits if set, 0xFF query bit1 (docs/EC-FINDINGS.md e65-esu round 1). CORRECTION: helper 0x11208 = BC-Link RMW bit set/clear (packed ch<<16|reg<<8|bit, 0x80AC decode), so CPU_OK-path 0x28500 = F01400 reg0x85 bit0 clear, not a 165120 timer. Power sequencing = F01400 companion regs 0B/0C/0D steps + F0C808 status poll. GPIO102 drive site still open (180x 0xF0C760-bank refs, none in D742 func). Image-dependent beads e65-bl6/e65-97y deferred +30d per user. Round-robin → e65-jts (EC thermal tables).
- 2026-12-28 (e65-esu CLOSED via subagent ses_d431a4bb7): GPIO102 hunt NEGATIVE for runtime drive - GPCTRL102=0x2000 alt-function (HSPI/ECGP group 101-104), GPOUT3 bit6 never toggled after init across all 180 anchor refs; bank layout GPCTRL=F0C400+4pin GPOUT=F0C600+4bank. EC does not sequence DDR_HVREF_RST_GATE; patch 0004 no-op stands, hardware pin measurement remains. Details EC-FINDINGS e65-esu round2. Skill gotcha added (net name != firmware drive; check function-select).
- 2026-12-28: user has a COMPLETE E6510 laptop (JCTY8 A00 = palmrest P/N, PP30LA chassis), charger lost. Adapter per service manual: 90W, 19.5V/4.62A cont (PA-10 family). Hands sequence revised: identity photos + battery-gauge LED count first (no power needed), dump run on battery only if charge healthy, thermal on AC only. Recorded on e65-4a3.
- 2026-12-28 (user machine identified): complete E6510 laptop on hand; board marking "NAL20 LA Rev 1.0" -> Compal LA-5571P = E6510 UMA board (Margaux UMA, Arrandale) — the exact target variant. Battery dead, charger misplaced, service tag illegible until powered. LA-5571P schematic was NOT in archive (we had LA-5573P DIS sister) — fetched via bioschematics Drive mirror (id 1MlBi2F8...; Telegram alt: t.me/abgm_manutencao_esquemas/12078) -> archive/schematics/Dell_E6510_LA-5571P_schematics.pdf (60pp, sha256 c4032cc7...). e65-bl6 (deferred) should now use LA-5571P as primary board when un-deferred.
- 2026-12-28 (Telegram haul): user downloaded abgm channel batch to ~/Downloads/Telegram Desktop (32MB, many models). E6510/E6410 items: LA-5571P telegram copy byte-identical to archived Drive copy (c4032cc7, not duplicated). Five distinct-hash alternate encodings retained in archive/schematics/telegram/: E6510 (4).pdf fd412583 (LA-5571P REV0 UMA 60pp), E6510_635051282 (2).pdf 86f2d817 (same REV0, 60pp), E6510 (Discrete) (2).pdf 4908e7c8 (LA-5573P REV0 DIS 69pp vs archived 70pp), E6410 LA-5471P.pdf ce978aac (REV0 UMA 57pp vs archived 58pp), E6410 LA-5472P (3).pdf 067ba398 (REV0 DIS 66pp). No new board/revision coverage; alternates kept for extraction-quality redundancy. Non-E65xx downloads left in user's folder untouched.
- 2026-12-28 (round e65-jts r1): sensor dispatcher @1E584 mechanics pinned (desc=[800830+i*4], temp slot 800830+36+3*i — stride 3 correction; type>=0x19 BC-Link path, 0x15-0x18 PCH handlers); caller @1E694 + fan-chip regs 23/21/0E. Nominal table @0x20EB4 raw bytes captured (30000 at +14). Remaining: zone calc @1EACC thresholds, descriptor ROM table/init, nominal stride decode. Image beads e65-bl6/97y deferred +30d confirmed.
- 2026-12-28 (round e65-rn6 r1): Unhuffme v2.4.2 (netgarage, sha256 96815239…) built + run on A17 ME update image: all Huffman modules MATCH, LZMA modules decompressed → derived/me-modules/ (local-only). NFTP has **15 modules** (me6.py listed 7). QST exports Fsc*/QstControlThread (fan-speed control); KERNEL/POLICY zero thermal strings → prediction: config3 (-k -w NFTP) works, config2 (-k) fails thermal. Definitive = QST ARC disassembly or 1 hardware run. A08 subagent (ses_d43264c1) still hunting in parallel.
- 2026-12-28 (e65-9ij audit, CLOSED): dell-flash-unlock predicted SUPPORTED on E6510 — EC cmd 0xB8 handler @0xA20A implements exact FDO query/enable/disable semantics (arg FF_0112 = host index 0x12; flag = bit6 of 0x800001). Residual = hardware unlock/flash run. Details docs/EC-FINDINGS.md e65-9ij.
- 2026-12-28 (IA repeat search, main session): CDX FOLDER prefix + both /bios/ prefixes + 10 exact A08 filename guesses + IA item search — **A08 absent everywhere** (IA 503s recovered on retry; exact guesses returned []). New IA item spotted: drivers.-7z_202512 (E6410) uninspected — subagent may follow up. Verdict strengthens: A08 likely never publicly existed / skipped rev.
- 2026-12-28 (A08 hunt COMPLETE, ses_d43264c1): verdict PROBABLY NEVER PUBLICLY EXISTED (like A02). Dell CatalogPC.cab (3.0MB) retains sibling-model A08s but zero E6510/E6410 A08; dependency chain A07->A09 (payload string "You must upgrade to A09 before flashing"); live HEAD A08 404 vs A09 200 controls; IA packs fully inspected (E6410 pack onlyBIOS=A17 identical; E6510 1.2GB pack 4254 entries, zero bios). Remaining unchecked: Dell forums (search endpoint dead), Akamai-blocked All-Driver-Versions API, Common Crawl inconclusive. Treat A08 as skipped number; A07->A09 is Dell-sanctioned. Details docs/RELEASES.md note.
- 2026-12-28 (e65-3tp CLOSED): BIOS A17 entry00 decompressed (python uefi-firmware): nested DXE FV 16MiB; DSDT decompiled (iasl) to derived/bios-extract/; root _PRT PR00/AR00 (37 entries, Clarksfield CPUID branch for bridges). Azalia verb table from module a0d7e505 matches WIP hda_verb.c on all 13 pins (codec+HDMI) - HDA placeholders verified dry. Details docs/BIOS-FINDINGS.md. Next: CI build workflow (user suggestion) to farm toolchain builds to GitHub Actions.
- 2026-12-28 (e65-1mu CLOSED): VBT block42 = template-identical entries across models; WIP diff localized (block2 children + timing bitfields +0x14a..); does not settle DP-A vs DPD_ (inteltool PP_CONTROL in dump remains). UK-time dashboard timestamp live (+00:00). CI: checkout@v7 verified on sha256 repo (v4/v5 fetch-by-SHA fails); Pages auto-publish on push works. Build workflow: first run failed gnat-major mismatch, fixed (install gnat-<gcc major>), cold-cache toolchain build in progress on runners. Parallel subagents launched: dashboard-speed (ses_d431ae22), QST disasm (ses_d431a4bbd), EC thermal zones (ses_d431a4bb8), GPIO102 hunt (ses_d431a4bb7), A08 hunt (ses_d43264c1).
- 2026-12-28 (e65-rn6 round2 via subagent ses_d431a4bbd): QST disassembled (ARC binutils built in scratch; base correction +0x2000 -> 0x2047C000). QST = thermal POLICY/protocol service (ControlThread debounce, WorkerThread indirect dispatch, protocol dispatcher - all RAM tables); ZERO direct PECI/SMLink/MMIO access (177 literals all RAM/pool/fourcc). Physical path behind external function pointers QST never installs (KERNEL/ROM/reserved-page candidates). Config2-fail/config3-work prediction neither contradicted nor proven (~60%); hardware run or installer trace remains definitive. Asm preserved derived/qst-work/ (local). Skill gotchas added (base-by-pointer-consistency, policy-vs-driver pointer installers).
- 2026-12-28 (e65-jts CLOSED via subagent ses_d431a4bb8): full EC thermal tables - 36B descriptors x25 @214E8, init @16800 variant groups, RPM steps 0/2400/2700/3100/3600 universal, per-variant curves in EC-FINDINGS. Corrections: stride 9B (add3=<<3, fixes r1 stride-3 error); nominal table @20EB4 = 1-entry stub returning 0 (30000 was neighbouring GPIO table). Dashboard-speed subagent done+pused (197d4b8, ~31ms startup-bound, marginal safe wins, output identical). checkout@v7 verified on sha256 repo (Pages run success); build workflow gnat-major fix pushed, cold-toolchain run on runners.
- 2026-12-28 (handover digest): original claude.ai handover digested into current structure — upstream snapshot + hard constraints → docs/UPSTREAM-STATUS.md, PFS findings/conclusions → docs/BIOS-FINDINGS.md (QST conclusion corrected by EC proof), README slimmed to overview/status/constraints/documentation-map. Original text preserved in git history (pre-digest README).
- 2026-12-28 (A08 API via user Chrome): Dell drivers page loaded clean in real Chrome (200, no bot challenge; curl was Akamai-blocked). Full list (98 drivers): BIOS rows = A17 (02 Jun 2017) + A07 (09 Mar 2011) only. A17/A16/A11/A09 drawers' All Driver Versions windows show A16-A11+A09 sequence, no A08 rendered; A07 drawer has NO All Driver Versions tab (5 tabs vs 6). APIs identified: POST /webapi/dep/driverbootstrapper, GET /dep/driverlist/packdriversbyproduct (198KB, session-bound: replay 204), /dep/api/driverlist/getnormalizedcontent. Virtualized drawer list would not scroll further via a11y actions - residual inconclusive slice, but UI+catalog evidence aligns: no A08.
- 2026-12-28 (A08 drawer manual check): user scrolled the All Driver Versions drawer (A17 family) to the bottom by hand and confirmed the rendered window (A16-A11, A09) was the complete list - no entries below A11, no A08. A08 inconclusive slice CLOSED. Combined verdict stands: A08 (and A02) were never publicly released.
