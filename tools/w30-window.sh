#!/bin/sh
# W30 window: pre-seed the SSMD member-0x0C descriptor at slot 0x0C with the
# stock literal offset 0x43a60, then run the interleaved unit-0x0c block at
# INIT (LATE_UNIT0C=0). The goal is class-0x19 and PERF 0x0d status 0.
#
# Run ONLY after a full PSU cold cycle with the owner present; the run leaves
# GPU1 dead0007 and needs another cold boot.
set -u
export SSMD_PROBE=0
export INIT_TOLERANT=1
export PRE_UNIT0C=1
export LATE_UNIT0C=0
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh
