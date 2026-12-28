#!/bin/sh
set -e
cd /src/coreboot/util
export CFLAGS="-O2 -static" LDFLAGS="-static"
mkdir -p /out
for u in inteltool ectool superiotool intelmetool; do
  make -C $u CC="gcc -static" LDFLAGS=-static >/tmp/$u.log 2>&1 && cp $u/$u /out/ && echo "ok $u" || { echo "FAIL $u"; tail -5 /tmp/$u.log; }
done
make -C cbmem CC="gcc -static -include endian.h" LDFLAGS=-static >/tmp/cbmem.log 2>&1 && cp cbmem/cbmem /out/ && echo ok cbmem || { echo FAIL cbmem; tail -5 /tmp/cbmem.log; }
cd autoport && CGO_ENABLED=0 GOCACHE=/tmp/gocache GOPATH=/tmp/gopath go build -o /out/autoport . >/tmp/ap.log 2>&1 && echo ok autoport || { echo FAIL autoport; tail -5 /tmp/ap.log; }
file /out/* 2>/dev/null || ls -la /out
