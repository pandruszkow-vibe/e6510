#!/usr/bin/env python3
"""Parse Intel flash descriptor (ICH8-6series layout). usage: ifd.py file offset_of_sig"""
import sys,struct
b=open(sys.argv[1],'rb').read(); s=int(sys.argv[2],16); base=s-0x10
r=lambda o: struct.unpack_from('<I',b,base+o)[0]
fl0,fl1,fl2=r(0x14),r(0x18),r(0x1c)
frba=((fl0>>16)&0xff)<<4; fcba=(fl0&0xff)<<4; nr=(fl0>>24)&7
fmba=(fl1&0xff)<<4; fpsba=((fl1>>16)&0xff)<<4; isl=fl1>>24
print(f'FLMAP0 {fl0:08x} FLMAP1 {fl1:08x} FLMAP2 {fl2:08x}; FRBA {frba:#x} FCBA {fcba:#x} FMBA {fmba:#x} FPSBA {fpsba:#x} PCH straps {isl}')
fc0=r(fcba); dens={0:'512K',1:'1M',2:'2M',3:'4M',4:'8M',5:'16M'}
print(f'FLCOMP {fc0:08x}: comp1 {dens.get(fc0&7)} comp2 {dens.get((fc0>>3)&7)}; NC={((fl0>>8)&3)+1} components')
names=['Descriptor','BIOS','ME','GbE','PDR']
for i,n in enumerate(names):
    v=r(frba+4*i); lo=(v&0x1fff)<<12; hi=((v>>16)&0x1fff)<<12|0xfff
    print(f'  FLREG{i} {n:10s} {v:08x}', 'unused' if lo>hi else f'{lo:#09x}-{hi:#09x} ({(hi-lo+1)//1024} KiB)')
for i in range(3):
    v=r(fmba+4*i); print(f'  FLMSTR{i+1} {v:08x}  read {(v>>16)&0xff:02x} write {(v>>24)&0xff:02x}')
print('  PCH straps:', ' '.join(f'{r(fpsba+4*i):08x}' for i in range(isl)))
