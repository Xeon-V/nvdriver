#!/bin/sh
# W34 stage 3: the 184/1380 gate — rail 781,250 uV, NDIV 184.
#
# Only after stage 2 is clean and after a fresh PSU cold cycle with the owner
# present.  Rail before clocks: P0_VOLT_UV=781250 is on the 6.25 mV grid and
# below the compiled MAX_SAFE_VOLT_UV (1,050,000); NDIV=184 is the stock
# loaded point.  The V/F table's operator ceiling is 1,068,750 uV, so 781,250
# is 287,500 uV below it.
#
# Expected: VOLT request 781250, live ~781250, NDIV 184 / 1380 MHz; stop on
# Xid/AER/SBE/DBE, a freeze, or dead0007.  External reset only; the run
# leaves GPU1 unbound.
set -u
export SSMD_PROBE=0
export INIT_TOLERANT=1
export VFE_ENABLE=0
export VFE_INVALIDATE=0
export LATE_UNIT0C=1
export PRE_UNIT0C=0
export PORT_MODE=1
export V100_PMU_SEED=0
export OPEN_TRACE=1
export PMU_POWER=1
export VOLT_GROUPS=1
export VOLT_INIT=1
export P0_VOLT_UV=781250
export INIT_GROUPS=0
export VOLT_EARLY=0
export VOLT_SET_LATE=0
export VOLT_AUTO=0
export NDIVS=184
export NDIV=184
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh
