#!/bin/sh
set -e
/bin/busybox --install -s 2>/dev/null || true
cd /src/pciutils-3.13.0
[ -f /usr/local/lib/libpci.a ] || exit 1

ls -la /usr/local/lib/libpci.a
cd /src/coreboot/util
for u in inteltool superiotool intelmetool; do
  make -C $u CC="gcc -static -I/usr/local/include -L/usr/local/lib" LDFLAGS="-static -L/usr/local/lib -lpci -lz" >/tmp/$u.log 2>&1 && cp $u/$u /out/ && echo "ok $u" || { echo "FAIL $u"; grep -m5 -iE 'error|install' /tmp/$u.log; }
done
