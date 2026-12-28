#!/usr/bin/env python3
"""Wrap a raw MEC50xx EC image (base 0) in an ARC600 ELF for objdump.
usage: ec2elf.py in.bin out.elf ; then arc-elf32-objdump -d out.elf
(arc-elf32 binutils: binutils-2.43 ./configure --target=arc-elf32 --disable-gdb --disable-sim;
 make MAKEINFO=true all-binutils)"""
import sys,struct
d=open(sys.argv[1],'rb').read()
sh=52+len(d); sh+=(-sh)%4
strtab=b'\0.text\0.shstrtab\0'
so=sh+3*40
e=bytearray(b'\x7fELF\x01\x01\x01'+b'\0'*9)
e+=struct.pack('<HHIIIIIHHHHHH',2,93,1,0,0,sh,0x302,52,0,0,40,3,2)
e+=d+b'\0'*((-len(e))%4)
e+=b'\0'*40
e+=struct.pack('<10I',1,1,6,0,52,len(d),0,0,2,0)
e+=struct.pack('<10I',7,3,0,0,so,len(strtab),0,0,1,0)
e+=strtab
open(sys.argv[2],'wb').write(e)
