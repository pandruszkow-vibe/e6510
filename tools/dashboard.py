#!/usr/bin/env python3
"""Generate the E6510 project dashboard (HTML) or print the full todo list.

Usage:
  dashboard.py [out.html]     write dashboard (default: dashboard.html)
  dashboard.py --todos        print all beads issues + code TODO/FIXME markers

Data sources: .beads/issues.jsonl (live), archive/ inventory (live),
and the BOARD_MATRIX below (hand-maintained from docs/, dated).
"""
import json
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Equivalent to html.escape(s) with the default quote=True, via a single-pass
# translate (html.escape does the same five replacements, & first). Avoids
# importing html (and html.entities); this script's runtime is startup-bound.
_ESCAPE_TABLE = {38: "&amp;", 60: "&lt;", 62: "&gt;", 34: "&quot;", 39: "&#x27;"}


def _escape(s):
    return s.translate(_ESCAPE_TABLE)


def load_issues():
    path = os.path.join(ROOT, ".beads", "issues.jsonl")
    issues = []
    try:
        f = open(path)
    except FileNotFoundError:
        return issues
    with f:
        for line in f:
            line = line.strip()
            if line:
                issues.append(json.loads(line))
    return issues


# S3 mirror status per local archive subdir (hand-maintained, dated;
# the bucket is e6510-gold-archive.lon1.digitaloceanspaces.com).
MIRROR_STATUS = {
    "bios": "S3 archive/bios/ ✓ (in 45-file verified backup, 2026-12-28)",
    "schematics": "S3 archive/schematics/ ✓ (incl. telegram/ alternates)",
    "manuals": "S3 archive/manuals/ ✓",
}
def _dir_stats(rel):
    """(count, bytes) for a local tree, scandir-recursive."""
    base = os.path.join(ROOT, rel)
    count = size = 0
    stack = [base]
    while stack:
        try:
            it = os.scandir(stack.pop())
        except OSError:
            continue
        with it:
            for entry in it:
                if entry.is_dir() and not entry.is_symlink():
                    stack.append(entry.path)
                elif entry.is_file():
                    count += 1
                    try:
                        size += entry.stat().st_size
                    except OSError:
                        pass
    return count, size


# S3-only holdings (not staged locally): (path, files, size, mirror note)
S3_ONLY_ROWS = [
    ("annex-e6510/ (S3 only)", "—", "—",
     "26 files · 1,877,683,656 B · manifest docs/annex-e6510-manifest.csv"),
    ("driver-packs/ (S3 only)", "—", "—",
     "3 files · E6510+E6410 IA packs + CatalogPC.cab"),
    ("annex-e6410/ (S3 only)", "—", "—",
     "2 E6410-specific files · 493,563,904 B · 24 catalog paths deduped to annex-e6510/ · manifest docs/annex-e6410-manifest.csv"),
]


def archive_inventory():
    rows = []
    base = os.path.join(ROOT, "archive")
    for sub in ("bios", "schematics", "manuals"):
        d = os.path.join(base, sub)
        if not os.path.isdir(d):
            continue
        size = count = 0
        stack = [d]
        while stack:
            try:
                it = os.scandir(stack.pop())
            except OSError:
                continue
            with it:
                for entry in it:
                    if entry.is_dir():
                        # Like os.walk(followlinks=False): don't descend
                        # into symlinked dirs (and don't count them).
                        if not entry.is_symlink():
                            stack.append(entry.path)
                    else:
                        count += 1
                        size += entry.stat().st_size
        rows.append((sub, count, size))
    return rows


# Board/feature support matrix. Status: ok | pending | hardware | blocked | unsupported
BOARD_MATRIX = [
    # (board, stock BIOS, coreboot build, libgfxinit, TSR/testimg, flash-unlock, notes)
    ("Latitude E6510 (Arrandale, UMA)", "ok", "ok", "ok", "hardware", "pending",
     "Patches 0001–0004 build on current HEAD (2026-12-28), NO_GFX_INIT + libgfxinit both rc=0; panel eDP confirmed; testimg QEMU-only so far."),
    ("Latitude E6510 (Clarksfield, NVS discrete)", "ok", "unsupported", "unsupported", "blocked", "pending",
     "No coreboot CPU support for Clarksfield (0x106Ex) — out of scope."),
    ("Latitude E6410 (Arrandale, UMA)", "ok", "ok", "ok", "hardware", "ok",
     "dell-flash-unlock confirmed upstream on E6410; libgfxinit build rc=0 on current HEAD (2026-12-28)."),
    ("Latitude E6410 (discrete)", "ok", "pending", "pending", "hardware", "pending",
     "LA-5472P schematic retained; NVS VBIOS available as option ROM."),
    ("Latitude E4310", "ok", "blocked", "blocked", "blocked", "pending",
     "Upstream WIP 76488 doesn't boot; not yet in our tree."),
]

FEATURE_NOTES = [
    ("EC thermal / fan (ME-dependent)", "hardware",
     "EC reads CPU temp only via PCH SMLink1 (ME-produced); neutered ME → fan minimum. Stock/whitelisted ME required; host governor designed (docs/FAN-GOVERNOR.md)."),
    ("DRAM reset gate", "ok",
     "EC GPIO102 (DDR_HVREF_RST_GATE), not PCH GPIO — patch 0004 fixes the S3 handler."),
    ("Panel interface", "ok",
     "2-lane eDP confirmed (VBT sweep + build strings + schematics); PP_CONTROL check pending dump."),
    ("ME configurations", "hardware",
     "5 configs ranked in docs/ME-PLAN.md; test matrix needs a unit + SPI programmer."),
    ("Bring-up rig (SPI clip, debug capture)", "blocked",
     "Highest-leverage hardware item; not yet assembled."),
    ("BIOS archive A01–A17 (excl. A08)", "ok",
     "32 packages retained locally with hashes; A08 unobtainable anywhere."),
]


_PILL_LABELS = {"ok": "OK", "pending": "Pending", "hardware": "Needs hardware",
                "blocked": "Blocked", "unsupported": "Unsupported",
                "open": "Open", "in_progress": "In progress", "closed": "Closed",
                "deferred": "Deferred"}

# Beads whose remaining work fundamentally needs the physical machine
# (powered unit, SPI dump/programmer, or measurements on it). Everything
# else still open is dry-available. Hand-maintained — update as beads
# complete or get re-scoped by dry sub-work.
HARDWARE_BLOCKED = {"e65-4a3", "e65-z5l", "e65-4e1", "e65-cu8",
                    "e65-91h", "e65-ch7", "e65-idv"}


def pill(status):
    return f'<span class="pill {_escape(status)}">{_PILL_LABELS.get(status, status)}</span>'


def todos_text(issues):
    out = []
    order = ["in_progress", "open", "blocked", "closed"]
    for st in order:
        group = [i for i in issues if i.get("status") == st]
        if not group:
            continue
        out.append(f"\n== {st.upper()} ({len(group)}) ==")
        for i in sorted(group, key=lambda x: (x.get("priority", 9), x["id"])):
            dep = ""
            for d in i.get("dependencies", []) or []:
                if d.get("type") == "blocks":
                    dep += f" [blocked by {d.get('depends_on_id')}]"
            out.append(f"P{i.get('priority')} {i['id']}: {i.get('title','')}{dep}")
            if i.get("notes"):
                out.append(f"    notes: {i['notes'][:300]}")
            if i.get("close_reason"):
                out.append(f"    closed: {i['close_reason'][:200]}")
    # Code TODO/FIXME markers in tracked sources
    markers = []
    skip_dirs = {".git", "archive", "derived", ".beads", "testimg"}
    for dirpath, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in skip_dirs]
        for fn in files:
            if fn != "dashboard.py" and fn.endswith((".py", ".sh", ".md", ".c", ".h", ".ads")):
                p = os.path.join(dirpath, fn)
                try:
                    with open(p, errors="ignore") as f:
                        for n, line in enumerate(f, 1):
                            if "TODO" in line or "FIXME" in line or "XXX" in line:
                                markers.append(f"{os.path.relpath(p, ROOT)}:{n}: {line.strip()[:160]}")
                except OSError:
                    pass
    if markers:
        out.append(f"\n== CODE TODO/FIXME ({len(markers)}) ==")
        out.extend(markers)
    return "\n".join(out) + "\n"


def dashboard_html(issues):
    esc = _escape
    counts = {}
    for i in issues:
        st = i.get("status", "?")
        counts[st] = counts.get(st, 0) + 1
    board_rows = "\n".join(
        "<tr>" + "".join([f"<td>{esc(r[0])}</td>"] + [f"<td>{pill(s)}</td>" for s in r[1:6]] +
                         [f"<td class='note'>{esc(r[6])}</td>"]) + "</tr>"
        for r in BOARD_MATRIX)
    feat_rows = "\n".join(
        f"<tr><td>{esc(name)}</td><td>{pill(st)}</td><td class='note'>{esc(note)}</td></tr>"
        for name, st, note in FEATURE_NOTES)
    updated = datetime.now(ZoneInfo("Europe/London")).isoformat(timespec="seconds")
    today = updated[:10]

    def status_label(i):
        du = i.get("defer_until") or ""
        if du and du[:10] > today:
            return "deferred"
        return i.get("status", "?")

    def issue_row(i):
        return (f"<tr><td>P{esc(str(i.get('priority')))}</td><td><code>{esc(i['id'])}</code></td>"
                f"<td>{esc(i.get('title',''))}</td><td>{pill(status_label(i))}</td>"
                f"<td class='note'>{esc((i.get('notes') or i.get('close_reason') or '')[:220])}</td></tr>")

    def by_priority(group):
        return sorted(group, key=lambda x: (x.get("priority", 9), x["id"]))

    _open = [i for i in issues if i.get("status") != "closed"]
    _closed = [i for i in issues if i.get("status") == "closed"]
    dry_issues = by_priority([i for i in _open if i["id"] not in HARDWARE_BLOCKED])
    phys_issues = by_priority([i for i in _open if i["id"] in HARDWARE_BLOCKED])
    closed_issues = by_priority(_closed)
    dry_rows = "\n".join(issue_row(i) for i in dry_issues) or "<tr><td colspan='5'>None</td></tr>"
    phys_rows = "\n".join(issue_row(i) for i in phys_issues) or "<tr><td colspan='5'>None</td></tr>"
    closed_rows = "\n".join(issue_row(i) for i in closed_issues) or "<tr><td colspan='5'>None</td></tr>"
    arch_rows = "\n".join(
        f"<tr><td>archive/{esc(sub)}/</td><td>{count}</td><td>{size/1e6:.1f} MB</td>"
        f"<td class='note'>{esc(MIRROR_STATUS.get(sub, '—'))}</td></tr>"
        for sub, count, size in archive_inventory())
    arch_rows += "\n" + "\n".join(
        f"<tr><td>{esc(p)}</td><td>{c}</td><td>{s}</td><td class='note'>{esc(n)}</td></tr>"
        for p, c, s, n in S3_ONLY_ROWS)
    _dc, _ds = _dir_stats("derived")
    _tc = _dir_stats("testimg/images")[0] + sum(
        1 for f in os.listdir(os.path.join(ROOT, "testimg/flash-roms")) if f.endswith(".rom"))
    _ts = _dir_stats("testimg/images")[1] + sum(
        os.path.getsize(os.path.join(ROOT, "testimg/flash-roms", f))
        for f in os.listdir(os.path.join(ROOT, "testimg/flash-roms")) if f.endswith(".rom"))
    arch_rows += (
        f"\n<tr><td>derived/</td><td>{_dc}</td><td>{_ds/1e6:.1f} MB</td>"
        f"<td class='note'>S3 derived/ ✓ (manifest docs/local-binaries-manifest.txt)</td></tr>"
        f"\n<tr><td>testimg/images + flash-roms/*.rom</td><td>{_tc}</td><td>{_ts/1e6:.1f} MB</td>"
        f"<td class='note'>S3 testimg/ ✓ (stale pre-0004 coreboot ROMs/TSR ELFs nuked 2026-12-28 — rebuild under e65-b37)</td></tr>")
    cards = "".join(
        f"<div class='card'><div class='num'>{n}</div><div>{esc(k.replace('_',' '))} issues</div></div>"
        for k, n in sorted(counts.items()))
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>E6510 coreboot port — dashboard</title>
<style>
:root {{ color-scheme: dark; }}
body {{ font-family: system-ui, sans-serif; background: #101418; color: #dfe6ee; margin: 2rem auto; max-width: 1100px; padding: 0 1rem; }}
h1 {{ font-size: 1.5rem; }} h2 {{ margin-top: 2.2rem; font-size: 1.15rem; border-bottom: 1px solid #26303c; padding-bottom: .3rem; }}
table {{ border-collapse: collapse; width: 100%; font-size: .9rem; }}
th, td {{ border: 1px solid #26303c; padding: .35rem .5rem; text-align: left; vertical-align: top; }}
th {{ background: #171e26; }} .note {{ color: #9fb0c0; font-size: .85rem; }}
.pill {{ padding: .1rem .45rem; border-radius: .8rem; font-size: .78rem; white-space: nowrap; }}
.pill.ok {{ background: #14532d; }} .pill.pending {{ background: #713f12; }}
.pill.hardware {{ background: #075985; }} .pill.blocked {{ background: #7f1d1d; }}
.pill.unsupported {{ background: #3f3f46; }} .pill.open {{ background: #713f12; }}
.pill.in_progress {{ background: #075985; }} .pill.closed {{ background: #14532d; }}
.pill.deferred {{ background: #4c1d95; }}
.cards {{ display: flex; gap: 1rem; flex-wrap: wrap; }}
.card {{ background: #171e26; border: 1px solid #26303c; border-radius: .5rem; padding: .8rem 1.2rem; }}
.card .num {{ font-size: 1.6rem; font-weight: 700; }}
code {{ color: #7dd3fc; }} .sub {{ color: #9fb0c0; }}
</style></head><body>
<h1>Dell Latitude E6510 → coreboot <span class="sub">— project dashboard (generated)</span></h1>
<p class="sub">Date updated: {updated}</p>
<p class="sub">Repo: github.com/pandruszkow-vibe/e6510 · Pages: pandruszkow-vibe.github.io/e6510 · Regenerate: <code>make dashboard</code> · Todos: <code>make todos</code> · Build: <code>make bios</code></p>
<div class="cards">{cards}</div>
<h2>Board support matrix</h2>
<table><tr><th>Board</th><th>Stock Dell BIOS</th><th>coreboot build (our patches)</th><th>libgfxinit</th><th>testimg / TSR</th><th>dell-flash-unlock</th><th>Notes</th></tr>
{board_rows}</table>
<h2>Feature status</h2>
<table><tr><th>Feature</th><th>Status</th><th>Notes</th></tr>{feat_rows}</table>
<h2>Work not blocked on physical hardware (dry-available) — {len(dry_issues)}</h2>
<table><tr><th>P</th><th>ID</th><th>Title</th><th>Status</th><th>Notes</th></tr>{dry_rows}</table>
<h2>Work blocked on physical hardware — {len(phys_issues)}</h2>
<table><tr><th>P</th><th>ID</th><th>Title</th><th>Status</th><th>Notes</th></tr>{phys_rows}</table>
<h2>Closed — {len(closed_issues)}</h2>
<table><tr><th>P</th><th>ID</th><th>Title</th><th>Status</th><th>Notes</th></tr>{closed_rows}</table>
<h2>Archive inventory — local gold (gitignored) + S3 mirror</h2>
<table><tr><th>Path</th><th>Local files</th><th>Local size</th><th>S3 mirror (bucket e6510-gold-archive)</th></tr>{arch_rows}</table>
</body></html>
"""


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--todos":
        sys.stdout.write(todos_text(load_issues()))
        return
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "dashboard.html")
    with open(out, "w") as f:
        f.write(dashboard_html(load_issues()))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
