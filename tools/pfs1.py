#!/usr/bin/env python3
"""Minimal Dell PFS v1 walker (written from scratch). usage: pfs1.py blob outdir"""
import struct,sys,os
d=open(sys.argv[1],'rb').read(); out=sys.argv[2]; os.makedirs(out,exist_ok=True)
assert d[:8]==b'PFS.HDR.'
ver,total=struct.unpack_from('<II',d,8); print('PFS ver',ver,'payload',hex(total))
i=16; n=0; end=16+total
while i+72<=end:
    g=d[i:i+16]; hv,=struct.unpack_from('<I',d,i+16); vt=d[i+20:i+24]
    v=struct.unpack_from('<4H',d,i+24)
    ds,dss,dm,dms=struct.unpack_from('<4I',d,i+40)
    p=i+72
    data=d[p:p+ds]; meta=d[p+ds+dss:p+ds+dss+dm]
    name=f'{n:02d}_{g.hex()[:8]}_{vt.decode(errors="replace").strip()}{".".join(map(str,v))}'
    open(f'{out}/{name}.data','wb').write(data)
    if dm: open(f'{out}/{name}.meta','wb').write(meta)
    print(n,hex(i),g.hex(),'hv',hv,vt,v,'data',hex(ds),'sig',hex(dss),'meta',hex(dm),'msig',hex(dms), data[:8])
    i=p+ds+dss+dm+dms; n+=1
print('end at',hex(i),'of',hex(end))
