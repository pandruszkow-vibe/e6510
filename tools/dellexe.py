#!/usr/bin/env python3
"""Find the PFS zlib stream in an old Dell BIOS exe. usage: dellexe.py exe out"""
import sys,zlib,re
d=open(sys.argv[1],'rb').read()
for m in re.finditer(rb'\x78[\x01\x5e\x9c\xda]',d):
    try: o=zlib.decompressobj().decompress(d[m.start():m.start()+(16<<20)])
    except Exception: continue
    if o[:8]==b'PFS.HDR.': open(sys.argv[2],'wb').write(o); print(sys.argv[1],hex(m.start()),len(o)); break
