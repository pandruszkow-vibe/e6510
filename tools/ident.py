#!/usr/bin/env python3
import sys,struct,re,glob,os
def strs(b,n=6,k=12):
    return [s.decode() for s in re.findall(rb'[ -~]{%d,}'%n,b)][:k]
for f in sorted(glob.glob(sys.argv[1]+'/*.data')):
    b=open(f,'rb').read(); print('====',os.path.basename(f),hex(len(b)))
    if b[:2]==b'U\xaa':
        p=struct.unpack_from('<H',b,0x18)[0]
        if b[p:p+4]==b'PCIR':
            ven,dev=struct.unpack_from('<HH',b,p+4); cls=b[p+0xd:p+0x10][::-1].hex(); ct=b[p+0x14]
            print(f'  OPROM PCI {ven:04x}:{dev:04x} class {cls} codetype {ct} size {b[2]*512:#x}')
        print('  ',strs(b,8,8))
    else:
        for sig in (b'\x5a\xa5\xf0\x0f',b'$FPT',b'$MN2',b'$VBT',b'_FVH',b'$MINIFAD'):
            L=[hex(m.start()) for m in re.finditer(re.escape(sig),b)]
            if L: print('  ',sig,L[:6])
        print('  ',strs(b,6,10))
