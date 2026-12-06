#!/bin/sh
# W32 window: the oracle-faithful runtime VFE re-init. Same INIT as W31
# (VFE_ENABLE=0 skips PERF 2 + class-0x19; tolerant; late-unit0c skip), but
# v100_vfe_invalidate=0: the runtime replays the GPU0 oracle sequence exactly
# (22 group re-posts at the fixed 0x14 wire length, then PERF 2, class-0x19,
# PERF 0x0d) without the non-stock PERF 0x0b invalidate that W31 hit 0x56 on.
#
# Evidence for the knob: the captured stock first-open stream and the GPU0
# runtime oracle (2026-12-05, t=0.96-1.01 s, all status 0) contain no PERF
# function 0x0b; the invalidate-first ordering was a W6 workaround from when
# group posts were still oversized (0x434 vs stock 0x14, fixed in af79de6c),
# and no run since that fix has reached the runtime group re-post.
#
# Run ONLY after a full PSU cold cycle with the owner present; the run leaves
# GPU1 dead0007 and needs another cold boot.
set -u
export SSMD_PROBE=0
export INIT_TOLERANT=1
export VFE_ENABLE=0
export VFE_INVALIDATE=0
export LATE_UNIT0C=1
export PRE_UNIT0C=0
exec sh /home/master/nvdriver-voyager/tools/w26-window.sh