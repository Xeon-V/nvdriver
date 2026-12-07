#!/bin/sh
# W35 autopilot: run the next OEM-informed isolation phase, but only when the
# owner has cold-booted AND opted in for that boot.
#
# Opt-in:  touch /tmp/opencode/w35-go        (owner, after a cold power cycle)
# State:   /tmp/opencode/w35-state           phase=1|2, boot=<uptime -s>
# Lock:    /tmp/opencode/w35-busy/           directory; holds the boot it belongs to
# Log:     /tmp/opencode/w35-autopilot.log
#
# Safety: refuses if the module is loaded, a gate/window is running, GPU1 is
# not stock-bound, fewer than two devices enumerate, or dead0007 is set. It
# consumes the opt-in marker, so one cold boot authorises at most one run.
# Phase 1 stops at gate entry; phase 2 adds the build-magic read. Neither
# posts to the PMU. Phase 0 (full) is deliberately not automated.
#
# The lock is claimed atomically with mkdir, so two invocations cannot both
# reach the window. A lock left by an earlier boot (a power loss during a run)
# is stale and is reclaimed; a lock from the current boot blocks.
set -u
export RTK_DISABLED=1
REPO=/home/master/nvdriver-voyager
GO=/tmp/opencode/w35-go
STATE=/tmp/opencode/w35-state
BUSY=/tmp/opencode/w35-busy
LOG=/tmp/opencode/w35-autopilot.log
mark() { echo "$(date -u +%FT%TZ) $*" >>"$LOG"; }

cd "$REPO" || exit 0
[ -e "$GO" ] || exit 0
pgrep -f 'validate_all\.sh|w26-window\.sh|w24-args\.sh' >/dev/null && exit 0
lsmod | grep -q '^nvidia_rs' && exit 0
[ "$(sudo -n dmesg 2>/dev/null | grep -c '414300ff dead0007')" = 0 ] || exit 0
case "$(readlink /sys/bus/pci/devices/0000:03:00.0/driver 2>/dev/null)" in
  *nvidia) ;;
  *) exit 0 ;;
esac
[ "$(timeout 10 nvidia-smi -L 2>/dev/null | wc -l)" = 2 ] || exit 0

boot=$(uptime -s)
last=$(sed -n 's/^boot=//p' "$STATE" 2>/dev/null)
[ "$boot" = "${last:-}" ] && exit 0          # this boot is used or unknown
phase=$(sed -n 's/^phase=//p' "$STATE" 2>/dev/null)
[ -n "${phase:-}" ] || phase=1
[ "$phase" = 3 ] && exit 0

# A lock whose recorded boot is not this boot was left by an earlier boot
# (e.g. a power loss during a run) and must not block this one. A lock from
# this boot means a run is active or crashed here: stay out.
busy_boot() { sed -n '1p' "$BUSY/boot" 2>/dev/null; }
claim() {
  if ! mkdir "$BUSY" 2>/dev/null; then
    if [ "$(busy_boot)" = "$boot" ]; then
      return 1
    fi
    mark "reclaiming stale lock (boot=$(busy_boot), this=$boot)"
    rm -f "$BUSY/boot" 2>/dev/null
    rmdir "$BUSY" 2>/dev/null || rm -f "$BUSY" 2>/dev/null
    mkdir "$BUSY" 2>/dev/null || return 1
  fi
  printf '%s\n' "$boot" >"$BUSY/boot" 2>/dev/null || return 1
  return 0
}
claim || exit 0
trap 'rm -f "$BUSY/boot" 2>/dev/null; rmdir "$BUSY" 2>/dev/null' EXIT HUP INT TERM
mark "start phase=$phase boot=$boot"
VOLT_PHASE="$phase" SSMD_PROBE=0 INIT_TOLERANT=1 VFE_ENABLE=0 \
VFE_INVALIDATE=0 LATE_UNIT0C=1 PRE_UNIT0C=0 PORT_MODE=1 V100_PMU_SEED=0 \
PMU_POWER=1 VOLT_GROUPS=1 VOLT_INIT=1 PMU_COPYOUT=0 VOLT_PROBE=0 \
P0_VOLT_UV=768750 INIT_GROUPS=0 OPEN_TRACE=1 NDIV=74 NDIVS=74 STEP_WAIT=10 \
sh tools/w26-window.sh >>"$LOG" 2>&1
rc=$?
mark "phase=$phase rc=$rc"
sudo -n dmesg 2>/dev/null \
  | grep -E 'bringup note 504d011[0-9a-f]|GV100 PMU power|GV100 P0 boost' \
  | tail -20 | sed 's/^/  /' >>"$LOG"
# Advance only on a clean window: a failed phase must be re-run (after a new
# cold boot and opt-in), not skipped. The boot is recorded either way, so this
# boot can never authorise a second run.
if [ "$rc" -eq 0 ]; then
  next=$((phase + 1))
else
  next=$phase
fi
printf 'phase=%s\nboot=%s\nlast_rc=%s\n' "$next" "$boot" "$rc" >"$STATE"
rm -f "$GO"                                   # one authorised run per opt-in
if [ "$rc" -eq 0 ]; then
  mark "done; next phase=$next requires a new cold boot + opt-in"
else
  mark "phase=$phase failed (rc=$rc); phase stays, next opt-in re-runs it"
fi
