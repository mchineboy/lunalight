# Lunalight in three phases. Each folder is a complete game; Phases 1 and 2 are locked.
#
#   make                 build Phase 3, the version in development
#   make run             build and start Phase 3 in VICE
#   make verify          check the locks and run Phase 3's checks
#   make run-phase1      start the original 1985 game
#   make run-phase2      build and start the locked 2026 version
#   make verify-locks    prove that Phases 1 and 2 have not changed
#   make phase3-TARGET   any target of phase3-triple-a/Makefile; the same for phase2-TARGET

X64SC  ?= x64sc
PYTHON ?= python3

PHASE1 := phase1-original
PHASE2 := phase2-2026
PHASE3 := phase3-triple-a

.PHONY: all run verify verify-locks run-phase1 run-phase2 clean

# The phases share one emulator; see the note in their Makefiles.
.NOTPARALLEL:

all:
	$(MAKE) -C $(PHASE3)

run:
	$(MAKE) -C $(PHASE3) run

verify: verify-locks
	$(MAKE) -C $(PHASE3) verify-blitz-gameplay

verify-locks:
	$(PYTHON) tools/locks.py

run-phase1:
	$(X64SC) -autostart $(PHASE1)/LUNALIGH.D64

run-phase2:
	$(MAKE) -C $(PHASE2) run

phase2-%:
	$(MAKE) -C $(PHASE2) $*

phase3-%:
	$(MAKE) -C $(PHASE3) $*

# Phase 2's build folder is left alone: Phase 3 takes the bank-0 game from it.
clean:
	$(MAKE) -C $(PHASE3) clean
