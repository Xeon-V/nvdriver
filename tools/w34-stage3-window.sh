#!/bin/sh
# W34 stage 3: seed=0 + PMU power + VOLT groups/init (the W33 corner,
# re-run on the fixed transport).
#
# Third staged re-run after the W33 freeze (fix 546f1b7e, tracing
# 50eeddd3).  This is the first execution of the init_done power path
# after the transport-aliasing fix: the gate needs seed=0 + volt_groups +
# volt_init, then v100_pmu_power posts the nine Perf/PMGR groups and the
# VOLT device/rail/policy + LOAD follow on the same callback transport.
# Stage notes 0x504d_0110..0116 and open trace 0x07..0x0b are all live.
#
# Run ONLY after stage 2 is clean and after a full PSU cold cycle with the
# owner present; the run leaves GPU1 unbound (and may leave dead0007) so it
# needs another cold boot.  Any freeze: external reset, no warm reboot, no
# stock rebind.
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
export P0_VOLT_UV=768750
export INIT_GROUPS=0
export VOLT_EARLY=0
export VOLT_SET_LATE=0
export VOLT_AUTO=0
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh
