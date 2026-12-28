#!/usr/bin/env python3
"""List ME gen2 manifest ($MN2) partitions and module names. usage: me6.py file"""
import sys,struct,re
b=open(sys.argv[1],'rb').read()
for m in re.finditer(rb'\$MN2',b):
    h=m.start()-0x1c
    hdrlen,hdrver,_,=struct.unpack_from('<III',b,h+4)
    major,minor,hotfix,build=struct.unpack_from('<4H',b,h+0x24)
    print(f'manifest @{h:#x}: FW {major}.{minor}.{hotfix}.{build}')
    # after RSA area, $MME entries
    seg=b[m.start():m.start()+0x4000]
    mods=[x.decode() for x in re.findall(rb'\$MME([A-Z0-9_]{2,16})',seg)]
    print('   modules:',' '.join(mods))
