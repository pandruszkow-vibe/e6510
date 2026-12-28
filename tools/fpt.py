#!/usr/bin/env python3
import sys,struct
b=open(sys.argv[1],'rb').read(); o=b.find(b'$FPT')
n,=struct.unpack_from('<I',b,o+4); print('FPT entries',n)
for i in range(n):
    e=o+0x1c+4+i*0x20
    name=b[e:e+4]; own=b[e+4:e+8]; off,ln,s1,s2,s3,fl=struct.unpack_from('<6I',b,e+8)
    print(f'  {name.decode(errors="replace"):4s} off {off:#09x} len {ln:#09x} ({ln//1024} KiB) flags {fl:08x}')
