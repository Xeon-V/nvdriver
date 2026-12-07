#!/bin/sh
# W34 stage 1: seed=0 with every port post OFF.
#
# First staged re-run after the W33 freeze (fix 546f1b7e, tracing 50eeddd3).
# It exercises only the seed=0 PMU boot/INIT path: no PMU power posts, no
# VOLT groups, no VOLT init.  open_trace=1 enables the open-path steps
# (0x4c4700f0 0x07..0x0b); the init_done entry note (0x504d_0110) is
# unconditional.  The 0x504d_0111..0116 stage notes need the port gate
# (seed=0 + volt_groups + volt_init) and intentionally stay off here.
#
# The post-wait power fallback still runs only when the board has no
# INA3221 (it does); that condition predates the port and is unchanged.
#
# Run ONLY after a full PSU cold cycle with the owner present; the run
# leaves GPU1 unbound (and may leave dead0007) so it needs another cold
# boot.  Any freeze: external reset, no warm reboot, no stock rebind.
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
export PMU_POWER=0
export VOLT_GROUPS=0
export VOLT_INIT=0
export INIT_GROUPS=0
export VOLT_EARLY=0
export VOLT_SET_LATE=0
export VOLT_AUTO=0
export P0_VOLT_UV=0
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh
