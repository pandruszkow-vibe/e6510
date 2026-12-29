#!/usr/bin/env python3
"""Enumerate FFS files in a firmware volume inside a Dell BIOS region blob.

Minimal parser (no uefi-firmware dependency): finds FV headers by the
_FVLE signature, walks 8-byte-aligned FFS files, reports GUID/type/size
and section types of each file body.

Usage: pei_fv_list.py <bios-region.bin> [fv-offset-hex]
With no offset, lists every FV in the image.
"""
import struct
import sys
import uuid


def fvs(data):
    out = []
    i = 0
    while True:
        i = data.find(b'_FVH', i + 1)
        if i < 0:
            break
        out.append(i - 40)  # signature sits 40 bytes into the FV header
    return out


def list_fv(data, base):
    hdrlen = struct.unpack_from('<H', data, base + 48)[0]
    print(f'FV @{base:#x} hdrlen={hdrlen}')
    off = base + hdrlen
    idx = 0
    fvlen = struct.unpack_from('<Q', data, base + 32)[0]
    while off < base + fvlen - 24:
        guid = data[off:off + 16]
        if guid == b'\x00' * 16:
            break
        size = struct.unpack_from('<I', data, off + 20)[0] & 0xFFFFFF
        if size < 24:
            print(f'  bad size at {off:#x}')
            break
        typ = data[off + 18]
        body = data[off + 24:off + size]
        secs = []
        so = 0
        while so + 4 <= len(body):
            ss = struct.unpack_from('<I', body[so:so + 4])[0] & 0xFFFFFF
            if ss < 4:
                break
            secs.append(f'{body[so + 3]:#04x}:{ss}')
            so = (so + ss + 3) & ~3
        u = uuid.UUID(bytes_le=guid)
        print(f'  {idx:3d} off={off - base:#07x} type=0x{typ:02x} '
              f'size={size:7d} guid={u} secs={",".join(secs[:5])}')
        off = (off + size + 7) & ~7
        idx += 1


data = open(sys.argv[1], 'rb').read()
if len(sys.argv) > 2:
    list_fv(data, int(sys.argv[2], 16))
else:
    for base in fvs(data):
        list_fv(data, base)
