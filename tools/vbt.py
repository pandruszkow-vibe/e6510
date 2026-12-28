#!/usr/bin/env python3
"""Carve the Intel VBT from a VBIOS option ROM and summarise its child devices.
usage: vbt.py rom.data [out.vbt]"""
import sys, struct
d = open(sys.argv[1], 'rb').read()
o = d.find(b'$VBT')
if o < 0: sys.exit('no $VBT')
sig = d[o:o+20].rstrip(b'\0 ').decode()
ver, hsz, vsz = struct.unpack_from('<HHH', d, o+0x14)
bdb = o + struct.unpack_from('<I', d, o+0x1c)[0]
vbt = d[o:o+vsz]
if len(sys.argv) > 2: open(sys.argv[2], 'wb').write(vbt)
bver, bhsz, bsz = struct.unpack_from('<HHH', d, bdb+16)
print(f'{sig} vbt_size={vsz} bdb_version={bver}')
p, end, blocks = bdb + bhsz, bdb + bsz, {}
while p + 3 <= end:
    bid, sz = d[p], struct.unpack_from('<H', d, p+1)[0]
    if bid == 0 or sz == 0: break
    blocks[bid] = d[p+3:p+3+sz]; p += 3 + sz
print('blocks:', sorted(blocks))
# Device types and dvo_port values per Linux intel_vbt_defs.h (DEVICE_TYPE_*
# for 915+; DVO_PORT_* enum is BDB 155+ — pre-155 dvo_port is legacy encoding,
# only DVOA/B/C defined, so port labels for BDB < 155 are unreliable).
TYPES = {0x1022: 'INT_LFP', 0x78C6: 'eDP', 0x68C6: 'DP', 0x60D6: 'DP_DUAL_MODE',
         0x60D2: 'HDMI', 0x1009: 'INT_TV'}
PORTS = {0: 'HDMI-A', 1: 'HDMI-B', 2: 'HDMI-C', 3: 'HDMI-D', 4: 'LVDS', 5: 'TV', 6: 'CRT',
         7: 'DP-B', 8: 'DP-C', 9: 'DP-D', 10: 'DP-A', 11: 'DP-E'}
if bver < 155:
    print('  note: pre-BDB155 dvo_port encoding, port labels unreliable')
g = blocks.get(2)
if g:
    csz = g[4]; kids = g[5:]
    for i in range(0, len(kids) - csz + 1, csz):
        c = kids[i:i+csz]
        h, t = struct.unpack_from('<HH', c)
        if t == 0: continue
        print(f'  child handle={h:#06x} type={t:#06x} {TYPES.get(t,"?")} dvo_port={c[16]} '
              f'{PORTS.get(c[16],"?")} ddc/aux={c[19]:#x}/{c[25] if csz>25 else 0:#x}')
if 40 in blocks:
    print('  LVDS options: panel_type =', blocks[40][0])
if 27 in blocks:
    print('  eDP block present (27), size', len(blocks[27]))
