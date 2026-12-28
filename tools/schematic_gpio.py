import re, subprocess, sys

PDF = 'archive/schematics/Dell_E6510_LA-5571P_schematics.pdf'
PAGES = [15, 16, 17, 18, 19, 31]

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
    out = f'/tmp/flashxml/la5571p-p{p}.xml'
    subprocess.run(['pdftohtml', '-xml', '-f', str(p), '-l', str(p), '-q', PDF, out],
                   check=False, capture_output=True)
    try:
        els = elements(out)
    except FileNotFoundError:
        print(f'page {p}: no xml'); continue
    for top, left, txt in els:
        gm = re.search(r'GPIO(\d+)', txt)
        if not gm:
            continue
        g = int(gm.group(1))
        mates = [e for e in els if abs(e[0] - top) <= 6 and e[1] != left and abs(e[1] - left) < 520]
        mates_txt = ' | '.join(e[2] for e in sorted(mates, key=lambda x: x[1]))
        found.setdefault(g, []).append((p, txt, mates_txt))

for g in sorted(found):
    for p, txt, mates in found[g][:2]:
        print(f'GPIO{g:03d} p{p} [{txt}] :: {mates[:180]}')
print('total GPIO pins seen:', len(found))
