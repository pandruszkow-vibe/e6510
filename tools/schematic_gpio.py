#!/usr/bin/env python3
"""Extract PCH GPIO pin -> net associations from a Dell schematic PDF.

Uses pdftohtml -xml coordinates: for every text element mentioning
GPIO<n>, take the nearest same-row (top within 6px) text elements on
each side (up to 2 per side, within 300px) as candidate net/function
names. Nearest-neighbour filtering (e65-bl6 round 2) replaces the
round-1 wide-window dump, which bled adjacent-column nets into rows.

Usage: schematic_gpio.py <pdf> <page,page,...> [tag]
Output lines: GPIO<n> p<page> [label] :: LEFT[] | RIGHT[]
"""
import re
import subprocess
import sys

PDF = sys.argv[1]
PAGES = [int(x) for x in sys.argv[2].split(',')]
TAG = sys.argv[3] if len(sys.argv) > 3 else 'out'


def elements(xmlpath):
    t = open(xmlpath, encoding='utf-8', errors='ignore').read()
    els = []
    for m in re.finditer(r'<text\s+([^>]*)>([^<]*)</text>', t):
        attrs, txt = m.group(1), m.group(2).strip()
        if not txt:
            continue
        mm = {k: int(v) for k, v in re.findall(r'(top|left|width|height)="(\d+)"', attrs)}
        if 'top' in mm and 'left' in mm:
            els.append((mm['top'], mm['left'], txt))
    return els


found = {}
for p in PAGES:
    out = f'/tmp/flashxml/{TAG}-p{p}.xml'
    subprocess.run(['pdftohtml', '-xml', '-f', str(p), '-l', str(p), '-q', PDF, out],
                   check=False, capture_output=True)
    try:
        els = elements(out)
    except FileNotFoundError:
        continue
    for top, left, txt in els:
        gm = re.search(r'GPIO(\d+)', txt)
        if not gm:
            continue
        g = int(gm.group(1))
        # nearest net-like token per side: nets are uppercase names with
        # _ or # (SIO_EXT_SCI#, USB_OC1#); exclude ball refs (AH45),
        # component refs (R123), pin numbers, BOM values (~D/% strings).
        def netlike(s):
            if '~' in s or '%' in s or s == txt:
                return False
            if re.fullmatch(r'[A-Z]{1,2}\d{1,3}', s):  # ball / comp ref
                return False
            if re.fullmatch(r'\d+', s):
                return False
            return bool(re.fullmatch(r'[A-Z][A-Z0-9_#+\-]*', s)) and len(s) >= 4

        row = [e for e in els if abs(e[0] - top) <= 6 and e[1] != left
               and abs(e[1] - left) < 520 and netlike(e[2])]
        lefts = sorted([e for e in row if e[1] < left], key=lambda x: -x[1])[:2]
        rights = sorted([e for e in row if e[1] > left], key=lambda x: x[1])[:2]
        ltxt = '|'.join(e[2] for e in sorted(lefts, key=lambda x: x[1]))
        rtxt = '|'.join(e[2] for e in rights)
        found.setdefault(g, []).append((p, txt, ltxt, rtxt))

for g in sorted(found):
    for p, txt, ltxt, rtxt in found[g]:
        print(f'GPIO{g:03d} p{p} [{txt}] :: L[{ltxt}] R[{rtxt}]')
print('total GPIO pins seen:', len(found))
