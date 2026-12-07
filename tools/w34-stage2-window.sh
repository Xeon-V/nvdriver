#!/bin/sh
# W34 stage 2: seed=0 + the fixed callback power path + VOLT (the W33 corner).
#
# The init_done gate is not reachable with v100_pmu_power=1 alone: it also
# requires P0_VOLT_UV != 0, volt_groups and volt_init.  This is therefore the
# first re-execution of the W33 corner on the fixed transport.  The callback
# power post refuses this board's multi-type-2 PWR_DEVICE table (#526) --
# `stage=2 a=0xffff`, `stage=7 a=0x0`, zero PMU commands, no halt -- and the
# three VOLT groups and LOAD then run on the same callback transport.
#
# Expected: notes 0x504d_0111..0115, power `stage=2 a=0xffff` + `stage=7
# a=0x0` with no stage 3-6, VOLT request 768750, no halt dump.  Any
# freeze/Xid/AER: external reset, no warm reboot, no stock rebind.
#
# Run ONLY after stage 1 is clean and after a full PSU cold cycle with the
# owner present; the run leaves GPU1 unbound (and may leave dead0007) so it
# needs another cold boot.
set -u
# Pinned knobs: never inherit these from the operator's shell.  PMU_COPYOUT
# must stay 0 (the PWR_DEVICE copy-out halts this PCIe V100 at PC 0x1bad),
# VOLT_PROBE must stay 0 (a no-surface probe halts the PMU).  NDIV 74 is the
# boot point this stage isolates; W34_STAGE selects the fail-closed verdict
# in w26-window.sh, and OPEN_TRACE below must reach w24 for 0x07..0x0b.
export PMU_COPYOUT=0
export VOLT_PROBE=0
export NDIV=74
export NDIVS=74
export W34_STAGE=2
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
export P0_VOLT_UV=768750
export INIT_GROUPS=0
export VOLT_EARLY=0
export VOLT_SET_LATE=0
export VOLT_AUTO=0
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh
