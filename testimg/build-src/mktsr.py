#!/usr/bin/env python3
"""Build a kexec-loadable ELF that runs coreboot's ramstage on top of vendor firmware.

usage: mktsr.py coreboot.rom ramstage.rmod out.elf [--rom-base 0x0c000000]

Segments (all physical == virtual, 32-bit protected mode entry from kexec purgatory):
  SHIM_BASE    : 20-byte entry shim + 4 KiB stack; pushes CBMEM_TOP and calls ramstage
  RAMSTAGE_BASE: ramstage rmodule payload, relocated offline, memsz incl. bss
  ROM_BASE     : copy of coreboot.rom (CONFIG_TSR_ROM_RAM_BASE) = CBFS boot media
CBMEM grows down from CBMEM_TOP (== SHIM_BASE).
"""
import struct, sys

SHIM_BASE = 0x0A000000
CBMEM_TOP = SHIM_BASE
RAMSTAGE_BASE = 0x0A100000
args = [a for a in sys.argv[1:] if not a.startswith('--')]
ROM_BASE = int(sys.argv[sys.argv.index('--rom-base') + 1], 16) if '--rom-base' in sys.argv else 0x0C000000
rom = open(args[0], 'rb').read()
elf = open(args[1], 'rb').read()

# --- load rmodule ELF: concatenate PT_LOAD segments at their vaddr (link base 0) ---
assert elf[:4] == b'\x7fELF' and elf[4] == 1, 'expect ELF32 rmodule'
phoff, = struct.unpack_from('<I', elf, 0x1c); phentsize, phnum = struct.unpack_from('<HH', elf, 0x2a)
img = bytearray()
for i in range(phnum):
    t, off, va, pa, fsz, msz, fl, al = struct.unpack_from('<8I', elf, phoff + i * phentsize)
    if t != 1: continue
    if len(img) < va + msz: img.extend(b'\0' * (va + msz - len(img)))
    img[va:va + fsz] = elf[off:off + fsz]
# --- rmodule header ---
(magic, ver, typ, pb, pe, rb, re_, link, progsz, entry, parb, pare, bssb, bsse) = struct.unpack_from('<HBB11I', img, 0)
assert magic == 0xF8FE and ver == 1, 'not an rmodule (magic %x)' % magic
payload = bytearray(img[pb:pe])
relocs = struct.unpack_from('<%dI' % ((re_ - rb) // 4), img, rb)
adj = RAMSTAGE_BASE - link
for r in relocs:
    o = r - link
    v, = struct.unpack_from('<I', payload, o)
    struct.pack_into('<I', payload, o, (v + adj) & 0xffffffff)
entry_abs = RAMSTAGE_BASE + (entry - link)
assert bssb - link <= progsz and progsz >= len(payload)
print(f'ramstage: link=0x{link:x} payload=0x{len(payload):x} memsz=0x{progsz:x} relocs={len(relocs)} entry=0x{entry_abs:08x}')
assert RAMSTAGE_BASE + progsz <= ROM_BASE, 'ramstage overlaps ROM copy'

# --- shim: cli; mov $stack,%esp; push $cbmem_top; push $0 (ret slot); mov $entry,%eax; jmp *%eax; hlt loop ---
stack_top = SHIM_BASE + 0x1000
shim = (b'\xfa' + b'\xbc' + struct.pack('<I', stack_top) + b'\x68' + struct.pack('<I', CBMEM_TOP)
        + b'\x6a\x00' + b'\xb8' + struct.pack('<I', entry_abs) + b'\xff\xe0' + b'\xf4\xeb\xfd')
# c_start.S reads the arg at 4(%esp): [esp]=fake return addr 0, [esp+4]=cbmem_top
# Multiboot v1 header (flags=0: loader uses ELF program headers); code follows at +12
MB_MAGIC, MB_FLAGS = 0x1BADB002, 0
mbhdr = struct.pack('<III', MB_MAGIC, MB_FLAGS, (-(MB_MAGIC + MB_FLAGS)) & 0xffffffff)
shim = mbhdr + shim
ENTRY = SHIM_BASE + len(mbhdr)

segs = [(SHIM_BASE, shim, 0x1000), (RAMSTAGE_BASE, bytes(payload), progsz), (ROM_BASE, rom, len(rom))]
# --- write ELF32 executable ---
ehsz, phsz = 52, 32
data_off = ehsz + phsz * len(segs)
out = bytearray(b'\x7fELF\x01\x01\x01' + b'\0' * 9)
out += struct.pack('<HHIIIIIHHHHHH', 2, 3, 1, ENTRY, ehsz, 0, 0, ehsz, phsz, len(segs), 40, 0, 0)
off = (data_off + 0xfff) & ~0xfff
blobs = []
for (addr, blob, memsz) in segs:
    out += struct.pack('<8I', 1, off, addr, addr, len(blob), memsz, 7, 0x1000)
    blobs.append((off, blob)); off = (off + len(blob) + 0xfff) & ~0xfff
for (o, blob) in blobs:
    out += b'\0' * (o - len(out)); out += blob
open(args[2], 'wb').write(out)
print(f'wrote {args[2]}: shim@0x{SHIM_BASE:x} ramstage@0x{RAMSTAGE_BASE:x} rom@0x{ROM_BASE:x} ({len(rom)>>20} MiB)')
