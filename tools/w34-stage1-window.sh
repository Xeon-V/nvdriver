#!/bin/sh
# W34 stage 1: seed=0 with the callback port gate OFF.
#
# First staged re-run after the W33 freeze (fixes 546f1b7e + c058dc5d,
# tracing 50eeddd3).
# The init_done gate needs volt_groups + volt_init + P0_VOLT_UV, so it stays
# off here: no callback power posts and no VOLT.  This card has no baseboard
# INA3221 (runtime_ina3221_init logs `poll=0xdead`), so the post-wait
# fallback still calls runtime_pmu_power_bringup and posts the nine VBIOS
# Perf/PMGR groups with PMU_COPYOUT=0.  That fallback path completed 9/9
# groups on 2026-12-03, so it is the low-risk control; stage 1 isolates the
# seed=0 boot/load/INIT path from the callback transport.
#
# Expected: open trace 0x07..0x0b; note 0x504d_0110; note 0x504d_0116 from
# the fallback; no 0x504d_0111..0115; `GV100 PMU power stage=7 a=0x9` and no
# stage-6 halt (the PWR_DEVICE copy-out stays off).  Any freeze/Xid/AER:
# external reset, no warm reboot, no stock rebind.
#
# Run ONLY after a full PSU cold cycle with the owner present; the run
# leaves GPU1 unbound (and may leave dead0007) so it needs another cold
# boot.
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
export W34_STAGE=1
export SSMD_PROBE=0
export INIT_TOLERANT=1
export VFE_ENABLE=0
export VFE_INVALIDATE=0
export LATE_UNIT0C=1
export PRE_UNIT0C=0
export PORT_MODE=1
export V100_PMU_SEED=0
export OPEN_TRACE=1
export PMU_POWER=0
export VOLT_GROUPS=0
export VOLT_INIT=0
export INIT_GROUPS=0
export VOLT_EARLY=0
export VOLT_SET_LATE=0
export VOLT_AUTO=0
export P0_VOLT_UV=0
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh
