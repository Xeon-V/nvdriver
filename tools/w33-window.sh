#!/bin/sh
# W33: OBJVOLT/INIT client-loop port verification (commit range 3dceeea3..69cd9b4d).
#
# Runs a fresh GPU1 with the seed path OFF so the new port is exercised:
#   - init_done waits for the PMU build magic (0xa7c66ad2),
#   - v100_pmu_power=1 posts the nine Perf/PMGR groups from this card's VBIOS
#     (GV100 PMU power stage=4 command 1..9 must all answer 0),
#   - the OBJVOLT +0x152 gate is evaluated from the captured P[20] table,
#   - volt_groups=1 volt_init=1 posts VOLT_DEVICE/RAIL/POLICY and VOLT_LOAD
#     (GV100 PMU VOLT load=0x0) before the card leaves INIT.
#
# Expected: stage-4 b=0 for all nine, VOLT load=0x0, no PMU CMDSTEP 0x2d/0x20+,
# no 504d00b... halt dump. Any dead0007 -> full PSU cold cycle, no rebind.
#
# Run ONLY after a full PSU cold cycle with the owner present; the run leaves
# GPU1 unbound (and may leave dead0007) so it needs another cold boot.
set -u
export SSMD_PROBE=0
export INIT_TOLERANT=1
export VFE_ENABLE=0
export VFE_INVALIDATE=0
export LATE_UNIT0C=1
export PRE_UNIT0C=0
export PORT_MODE=1
export V100_PMU_SEED=0
export VOLT_GROUPS=1
export VOLT_INIT=1
export P0_VOLT_UV=768750
export PMU_POWER=1
export INIT_GROUPS=0
export VOLT_EARLY=0
export VOLT_SET_LATE=0
export VOLT_AUTO=0
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh
