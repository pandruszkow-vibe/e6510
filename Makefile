# Top-level build driver for the E6510/E6410 coreboot port.
#
# The actual build happens in a scratch coreboot tree OUTSIDE this repo
# (coreboot refuses paths with spaces, and its tree/toolchain are large):
#   CB ?= ~/e6510-build/coreboot
# Override:  make CB=/path/to/coreboot <target>
#
# Typical flow (fresh machine, in order):
#   make toolchain        # i386-elf crossgcc (C+Ada) + pinned IASL into $(CB)
#   make patches          # reset $(CB) to origin/main, apply coreboot-patches/ in order
#   make build-e6510      # NO_GFX_INIT flash config + SeaBIOS + Dell VBIOS
#   make build-gfx        # same, with libgfxinit (needs Ada crossgcc)
# Host deps for toolchain: gcc/gnat of the SAME major version (see log/NOTES.md
# 2026-12-28: gcc-15 needs gnat-15; unversioned gnatmake/gnatbind shims are
# created in ~/e6510-build/hostbin when only versioned names exist).

CB      ?= $(HOME)/e6510-build/coreboot
BUILD   ?= $(HOME)/e6510-build
JOBS    ?= $(shell nproc)
VARIANT ?= e6510
PATCHES := $(sort $(wildcard coreboot-patches/000*.patch))

.PHONY: all toolchain clone patches vbios config build build-gfx clean help bios todos dashboard pages

all: build

help:
	@echo "targets: toolchain clone patches vbios config build build-gfx  (VARIANT=e6510|e6410, CB=$(CB))"

# --- scratch coreboot tree -------------------------------------------------
clone:
	@if [ ! -d "$(CB)/.git" ]; then \
		mkdir -p $(BUILD); \
		git clone --depth 1 --filter=blob:none https://github.com/coreboot/coreboot.git $(CB); \
	fi

# Reset scratch tree to pristine origin/main and apply patches in order.
# Only untracked paths created by our patches are cleaned — the toolchain
# under util/crossgcc/xgcc is preserved.
patches: clone
	git -C $(CB) fetch origin main
	git -C $(CB) reset --hard origin/main
	git -C $(CB) clean -fd src/mainboard/dell/ironlake_latitude \
		util/autoport/ironlake.go util/autoport/ibexpeak.go
	@for p in $(PATCHES); do echo "apply $$p"; git -C $(CB) apply $(CURDIR)/$$p || exit 1; done

# --- toolchain (canonical crossgcc, C+Ada, plus pinned IASL) ---------------
toolchain: clone
	@mkdir -p $(BUILD)/hostbin
	@for t in gnat gnatbind gnatmake gnatchop gnatclean gnatlink gnatname gnatprep gnatkr gnatls; do \
		if ! command -v $$t >/dev/null 2>&1 && [ -x /usr/bin/$$t-15 ]; then \
			ln -sf /usr/bin/$$t-15 $(BUILD)/hostbin/$$t; \
		fi; \
	done
	rm -rf $(CB)/util/crossgcc/xgcc
	cd $(CB) && PATH="$(BUILD)/hostbin:$$PATH" util/crossgcc/buildgcc -p i386-elf -l c,ada -j $(JOBS)
	$(MAKE) -C $(CB) iasl

# --- Dell Intel VBIOS staging (entry 06 of A17, per flash-roms build) ------
vbios:
	mkdir -p $(BUILD)/vbios
	cp derived/extracted/e6510a17/06_*.data $(BUILD)/vbios/e6510.rom
	cp derived/extracted/e6410a17/06_*.data $(BUILD)/vbios/e6410.rom

# --- config ----------------------------------------------------------------
config: vbios
	cp testimg/flash-roms/config-$(VARIANT) $(CB)/.config
	sed -i 's|CONFIG_VGA_BIOS_FILE=.*|CONFIG_VGA_BIOS_FILE="$(BUILD)/vbios/$(VARIANT).rom"|' $(CB)/.config
	$(MAKE) -C $(CB) olddefconfig

# --- builds ----------------------------------------------------------------
build: config
	$(MAKE) -C $(CB) -j$(JOBS)
	@echo "ROM: $(CB)/build/coreboot.rom (12 MiB, BIOS region only — see testimg/README.md before flashing)"

build-gfx: config
	sed -i 's|# CONFIG_MAINBOARD_USE_LIBGFXINIT is not set|CONFIG_MAINBOARD_USE_LIBGFXINIT=y|; s|CONFIG_NO_GFX_INIT=y|# CONFIG_NO_GFX_INIT is not set|' $(CB)/.config
	$(MAKE) -C $(CB) olddefconfig
	$(MAKE) -C $(CB) -j$(JOBS)
	@echo "ROM (libgfxinit): $(CB)/build/coreboot.rom"

clean:
	-$(MAKE) -C $(CB) clean

# --- the coreboot ROM (default variant; VARIANT=e6410 to switch) -----------
bios: build

# --- project dashboard / todo list ------------------------------------------
dashboard:
	python3 tools/dashboard.py dashboard.html
	@echo "Dashboard: $(CURDIR)/dashboard.html"

todos:
	@python3 tools/dashboard.py --todos

# Publish dashboard to gh-pages branch (Pages source: branch gh-pages, path /;
# enabling Pages itself needs a token with admin on this repo — see log/NOTES.md)
pages:
	./tools/publish-pages.sh
