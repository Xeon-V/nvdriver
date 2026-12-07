#!/bin/sh
# W34 stage 2: seed=0 + the PMU power posts, no VOLT.
#
# Second staged re-run after the W33 freeze (fix 546f1b7e, tracing
# 50eeddd3).  With volt_groups=0/volt_init=0 the init_done port block stays
# off, so the power bringup runs from the post-wait_init caller: exercises
# the fixed runtime_pmu_power_bringup without the VOLT group posts.
#
# Run ONLY after stage 1 is clean and after a full PSU cold cycle with the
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
export VOLT_GROUPS=0
export VOLT_INIT=0
export INIT_GROUPS=0
export VOLT_EARLY=0
export VOLT_SET_LATE=0
export VOLT_AUTO=0
export P0_VOLT_UV=0
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh
