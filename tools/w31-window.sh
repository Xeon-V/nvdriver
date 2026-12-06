#!/bin/sh
# W31 window: skip PERF 2 and class-0x19 at INIT (VFE_ENABLE=0), skip the
# unit-0x0c block (LATE_UNIT0C=1), tolerate PERF 0x0d at INIT, and let the
# runtime VFE re-init send PERF 2 + class-0x19 + PERF 0x0d with the VFE state.
#
# Run ONLY after a full PSU cold cycle with the owner present; the run leaves
# GPU1 dead0007 and needs another cold boot.
set -u
export SSMD_PROBE=0
export INIT_TOLERANT=1
export VFE_ENABLE=0
export LATE_UNIT0C=1
export PRE_UNIT0C=0
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh
