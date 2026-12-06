#!/bin/sh
# W29 window: tolerate the class-0x19 Perf Load at INIT (it answers 0x40
# before the VFE state exists), keep the unit-0x0c block skipped at INIT,
# and re-post it only after the late SSMD descriptor is found.
#
# Run ONLY after a full PSU cold cycle with the owner present; the run
# leaves GPU1 dead0007 and needs another cold boot.
set -u
export SSMD_PROBE=0
export INIT_TOLERANT=1
export LATE_UNIT0C=1
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh
