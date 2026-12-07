#!/bin/sh
# W24: read the PMU LS argument block with AUTO_READ (1 << 25), the stock
# trace's DMEM read mode (0x2001b20 at line 147697, 0x2001ba0 at 147715).
#
# W23 opened the DMEM port with AUTO_WRITE (1 << 24) and read the 0xbadd3e3a
# fill. W24 also logs the twelve words the boot built, the control word
# `write_arguments` used, the boundary read (raw), and the surface VA, so the
# first open can be compared word-for-word with the stock trace's 0xffd0
# block: 0x202fbf00, 0,0,0,0,0,0,0x04000000, 0,0x20207a00, 0,0.
#
# This script never touches lmchat.service. The caller frees the cards with
# POST /api/stop on the switchboard (model stop, lmchat stays up) and restores
# the route only after a cold boot; the probe unload leaves dead0007.
set -u
export RTK_DISABLED=1
BDF=0000:03:00.0
NDIVS=${NDIVS:-"74"}
NDIV=${NDIV:-74}
SSMD_PROBE=${SSMD_PROBE:-1}
INIT_TOLERANT=${INIT_TOLERANT:-0}
LATE_UNIT0C=${LATE_UNIT0C:-1}
PRE_UNIT0C=${PRE_UNIT0C:-0}
VFE_ENABLE=${VFE_ENABLE:-1}
VFE_INVALIDATE=${VFE_INVALIDATE:-1}
STEP_WAIT=${STEP_WAIT:-8}
# OBJVOLT/INIT port knobs: defaults keep every earlier window unchanged.
V100_PMU_SEED=${V100_PMU_SEED:-1}
INIT_GROUPS=${INIT_GROUPS:-0}
VOLT_GROUPS=${VOLT_GROUPS:-0}
VOLT_PROBE=${VOLT_PROBE:-0}
VOLT_EARLY=${VOLT_EARLY:-0}
VOLT_INIT=${VOLT_INIT:-0}
VOLT_SET_LATE=${VOLT_SET_LATE:-0}
VOLT_AUTO=${VOLT_AUTO:-0}
PMU_POWER=${PMU_POWER:-0}
PMU_COPYOUT=${PMU_COPYOUT:-0}
P0_VOLT_UV=${P0_VOLT_UV:-0}
# OBJVOLT isolation: 0 full init_done block, 1 stop at gate entry, 2 stop
# after the build-magic read. Default 0 keeps every earlier window unchanged.
VOLT_PHASE=${VOLT_PHASE:-0}
# Review #534: INIT-callback posts are fail-closed until the OEM INIT setup
# exists. 1 is the supervised isolation escape hatch (unsafe; freezes).
VOLT_UNSAFE=${VOLT_UNSAFE:-0}
# PORT_MODE=1 drops the seed-path INIT PERF 2 expectation (the port posts
# Perf/Pmgr and VOLT from the INIT client callback instead).
PORT_MODE=${PORT_MODE:-0}
# open_trace=1 enables the open-path step notes (0x4c4700f0) that bracket
# pre-init/init/load and the upper levels; off preserves every earlier window.
OPEN_TRACE=${OPEN_TRACE:-0}
QA=/home/master/.cache/driver-qa
STAMP=$(date +%Y%m%d-%H%M%S)
LOG=$QA/w24-$STAMP.log
exec >>"$LOG" 2>&1
mark() { echo "$(date +%H:%M:%S) $*"; sync; }
notes() {
  dmesg | grep -E 'bringup note (5356|564f0|414300ff)|PMU CMDSTEP|GV100 PMU (power|VOLT)|GV100 (P0 boost|VID priv)' | tail -60 | tr '\n' '|'
}

cd /home/master/nvdriver-voyager || exit 1
mark "W24 start boot=$(uptime -s) ndivs='$NDIVS' vfe=$VFE_ENABLE inv=$VFE_INVALIDATE pre=$PRE_UNIT0C late=$LATE_UNIT0C tolerant=$INIT_TOLERANT seed=$(sha256sum /lib/firmware/nvidia-rs/pmu-seed/0000-03-00.0.bin | cut -d' ' -f1) module=$(sha256sum kernel-open/nvidia_rs.ko | cut -d' ' -f1)"
mark "W24 knobs seed=$V100_PMU_SEED init_groups=$INIT_GROUPS volt_groups=$VOLT_GROUPS volt_probe=$VOLT_PROBE volt_early=$VOLT_EARLY volt_init=$VOLT_INIT volt_set_late=$VOLT_SET_LATE volt_auto=$VOLT_AUTO pmu_power=$PMU_POWER pmu_copyout=$PMU_COPYOUT p0_volt_uv=$P0_VOLT_UV ndiv=$NDIV port_mode=$PORT_MODE open_trace=$OPEN_TRACE"
/home/master/sm70-guard.sh >/dev/null 2>&1 && mark "guard PASS" || mark "guard FAIL"
mark "ecc baseline gpu1: $(nvidia-smi --query-gpu=ecc.errors.corrected.aggregate.total,ecc.errors.uncorrected.aggregate.total --format=csv,noheader -i 1 2>&1 | tr '\n' ' ')"
sudo -n dmesg -T > "$QA/w24-prewindow-$STAMP.log" 2>/dev/null
if sudo -n dmesg | grep -q "414300ff dead0007"; then
  mark "DEAD0007 ALREADY SET: refuse"
  exit 2
fi
if lsmod | grep -q "^nvidia_rs"; then
  mark "nvidia_rs already loaded: cold power off required; refuse"
  exit 4
fi
# The card must be free: the caller stops the model through the switchboard.
used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 1 2>/dev/null | tr -d ' ')
case "$used" in
  ''|*[!0-9]*) mark "gpu1 usage unreadable: refuse"; exit 5 ;;
esac
if [ "$used" -ge 1000 ]; then
  mark "GPU1 still busy (${used} MiB): stop the route first; refuse"
  exit 5
fi
sudo -n dmesg -C >/dev/null 2>&1
mark "dmesg ring cleared"
# netdata's `nvidia-smi -q -x -l 5` holds /dev/nvidia1 open and blocks the
# stock unbind (W24 hung at "non-zero usage count"). Never lmchat.
systemctl stop netdata.service nvidia-persistenced.service 2>/dev/null
mark "monitor services stopped"

cp analysis/closed-driver-580/seed-w14.bin /lib/firmware/nvidia-rs/pmu-seed/0000-03-00.0.bin
mark "seed installed: $(sha256sum /lib/firmware/nvidia-rs/pmu-seed/0000-03-00.0.bin | cut -d' ' -f1)"
rmmod nvidia_drm 2>/dev/null; mark "rmmod drm rc=$?"
rmmod nvidia_modeset 2>/dev/null; mark "rmmod modeset rc=$?"
sleep 1

echo "$BDF" > /sys/bus/pci/drivers/nvidia/unbind 2>/dev/null
mark "unbind stock rc=$?"
sleep 2
# Every parameter name must exist in the .ko: the kernel only logs
# "unknown parameter ... ignored" and insmod still returns 0, silently
# leaving the knob at its default (the first phase-1 attempt died that way
# with `volt_phase` vs `v100_volt_phase`).
known=$(modinfo -F parm kernel-open/nvidia_rs.ko 2>/dev/null | cut -d: -f1)
for p in pci_target v100_pmu_seed v100_pmu_vfe_enable v100_vfe_invalidate \
         v100_ssmd_probe v100_init_tolerant v100_late_unit0c v100_pre_unit0c \
         v100_vf_ndiv v100_p0_gpc_ndiv v100_p0_gpc_max_ndiv v100_p0_rail_extra_uv \
         v100_vf_period v100_vf_settle volt_groups volt_init volt_set_late \
         volt_auto volt_probe volt_early init_groups v100_volt_phase \
         volt_unsafe_init_post v100_p0_volt_uv v100_pmu_power v100_pmu_copyout \
         open_trace runtime_engines; do
  if ! printf '%s\n' "$known" | grep -qx "$p"; then
    mark "STOP: module has no parameter '$p'; insmod would silently ignore it"
    exit 8
  fi
done
mark "params verified against the module"
insmod kernel-open/nvidia_rs.ko \
  pci_target=$BDF \
  v100_pmu_seed=$V100_PMU_SEED v100_pmu_vfe_enable=$VFE_ENABLE v100_vfe_invalidate=$VFE_INVALIDATE v100_ssmd_probe=$SSMD_PROBE v100_init_tolerant=$INIT_TOLERANT v100_late_unit0c=$LATE_UNIT0C v100_pre_unit0c=$PRE_UNIT0C \
  v100_vf_ndiv=$NDIV v100_p0_gpc_ndiv=$NDIV v100_p0_gpc_max_ndiv=204 \
  v100_p0_rail_extra_uv=0 v100_vf_period=1 v100_vf_settle=1 \
  volt_groups=$VOLT_GROUPS volt_init=$VOLT_INIT volt_set_late=$VOLT_SET_LATE volt_auto=$VOLT_AUTO volt_probe=$VOLT_PROBE volt_early=$VOLT_EARLY init_groups=$INIT_GROUPS \
  v100_volt_phase=$VOLT_PHASE volt_unsafe_init_post=$VOLT_UNSAFE \  v100_p0_volt_uv=$P0_VOLT_UV v100_pmu_power=$PMU_POWER v100_pmu_copyout=$PMU_COPYOUT \
  open_trace=$OPEN_TRACE runtime_engines=1
insmod_rc=$?
mark "insmod rc=$insmod_rc"
if [ "$insmod_rc" -ne 0 ]; then
  mark "STOP: insmod failed rc=$insmod_rc; nothing loaded, no first open"
  exit "$insmod_rc"
fi
sleep 3
mark "rs loaded: $(lsmod | grep nvidia_rs | tr '\n' ' ')"

# Keep the launcher's own exit status: `timeout ... | tail` returned tail's
# rc, so a failed or timed-out first open looked like a success. Capture the
# real rc and stop before the BAR3 surface read and the ladder; the module is
# torn down and the first failure (not a cleanup failure) is the exit code.
timeout -k 5 300 python3 tools/rmapi_namespace_launcher.py \
  --gpu-node 0=/dev/nvidia-rs-rmapi-gpu0 --bdf 0=$BDF -- nvidia-smi \
  >"$QA/w24-launcher-$STAMP.out" 2>&1
launcher_rc=$?
tail -10 "$QA/w24-launcher-$STAMP.out"
mark "launcher rc=$launcher_rc"
mark "after first open: $(notes)"
if [ "$launcher_rc" -ne 0 ]; then
  mark "STOP: first open failed rc=$launcher_rc; no BAR3 read, no ladder"
  timeout 60 sh -c "echo $BDF > /sys/bus/pci/drivers/nvidia_rs/unbind" 2>/dev/null
  mark "unbind rs rc=$?"
  rmmod nvidia_rs 2>/dev/null; mark "rmmod rs rc=$?"
  if dmesg | grep -q "414300ff dead0007"; then
    mark "DEAD0007 after failed first open: no stock rebind, no warm reboot; cold boot required"
  fi
  exit "$launcher_rc"
fi
# W29: the START (without the unit-0x0c block) must accept its 30 commands;
# PERF 2 answers 0x56 at INIT on this PCIe VBIOS and the class-0x19 then
# answers 0x40. Both are tolerated at INIT (the runtime VFE re-init sends
# them again), so only an unexpected nonzero fails here.
bad=$(dmesg | grep -E 'bringup note 564f03[0-9a-f][0-9a-f]' | grep -vE '564f031e 80000056|564f031f 80000040' | awk '$8 != "00000000"' | tail -5)
if [ -n "$bad" ]; then
  mark "INIT COMMAND FAILED: $bad"
  mark "STOP: the stock INIT sequence did not match the expected statuses"
  echo "$BDF" > /sys/bus/pci/drivers/nvidia_rs/unbind 2>/dev/null
  rmmod nvidia_rs 2>/dev/null
  exit 6
fi
if [ "$PORT_MODE" = 1 ]; then
  mark "INIT PERF 2 check skipped (port mode: seed path not replayed)"
elif dmesg | grep -q 'bringup note 535600e5'; then
  mark "INIT PERF 2 skipped 0x56 (known PCIe); runtime retries"
elif dmesg | grep -q 'bringup note 535600e6'; then
  mark "INIT PERF 2 skipped by VFE_ENABLE=0; runtime retries"
elif dmesg | grep -q 'bringup note 564f031e 00000000'; then
  mark "INIT PERF 2 accepted"
else
  mark "INIT PERF 2 note absent"
  echo "$BDF" > /sys/bus/pci/drivers/nvidia_rs/unbind 2>/dev/null
  rmmod nvidia_rs 2>/dev/null
  exit 7
fi
mark "port magic: $(dmesg | grep -E 'bringup note 504d00b[67]' | tail -2 | tr '\n' '|')"
mark "port power: $(dmesg | grep -E 'GV100 PMU power' | tail -12 | tr '\n' '|')"
mark "port volt: $(dmesg | grep -E 'GV100 PMU VOLT|PMU CMDSTEP|PMU RXFAIL' | tail -8 | tr '\n' '|')"
c19=$(dmesg | grep -E 'bringup note (53560112|564f0440)' | tail -2 | tr '\n' ' ')
mark "class-0x19: ${c19:-absent}"
surface=$(python3 - <<'PY'
import mmap, os
try:
    fd = os.open('/sys/bus/pci/devices/0000:03:00.0/resource3', os.O_RDONLY)
    try:
        m = mmap.mmap(fd, 0x207a00, mmap.MAP_SHARED, mmap.PROT_READ, offset=0x8000)
        print(m[0x1d1130:0x1d1140].hex())
    finally:
        os.close(fd)
except Exception as e:
    print('ERR:%s' % e)
PY
)
mark "group0 surface=$surface"
mark "alarm: $(dmesg | grep -E '414300ff|Xid|AER' | tail -3 | tr '\n' ' ')"

sleep "$STEP_WAIT"
mark "runtime notes: $(notes)"
inv=$(dmesg | grep 'bringup note 564f04f0' | tail -1)
case "$inv" in
  *" 00000000") mark "VFE_INVALIDATE accepted: $inv" ;;
  "") mark "VFE_INVALIDATE note absent; runtime not reached (continuing)" ;;
  *) mark "VFE_INVALIDATE status: $inv (continuing; runtime evidence below)" ;;
esac
late=$(dmesg | grep -E 'bringup note 5356(008f|0150)' | tail -2 | tr '\n' ' ')
mark "late SSMD/unit0c: ${late:-absent}"
plan=$(dmesg | grep -E 'bringup note 535600(e8|e9|ea|eb|ed|ee|ef)' | tail -7 | tr '\n' ' ')
mark "plan/curve: ${plan:-absent}"
if dmesg | grep -q "414300ff dead0007"; then
  mark "DEAD0007 after runtime start: leave GPU1 unbound; cold boot required"
  exit 3
fi

rc=0
for n in $NDIVS; do
  mark "ladder ndiv=$n"
  echo "$n" > /sys/module/nvidia_rs/parameters/v100_vf_ndiv 2>/dev/null
  mark "write v100_vf_ndiv=$n rc=$?"
  sleep "$STEP_WAIT"
  mark "ndiv=$n notes: $(notes)"
  mark "ndiv=$n alarm: $(dmesg | grep -E '414300ff|Xid|AER' | tail -2 | tr '\n' ' ')"
  if dmesg | grep -q "414300ff dead0007"; then
    mark "DEAD0007 at ndiv=$n: stop ladder"
    rc=3; break
  fi
  if dmesg | grep -q "535600e1"; then
    mark "TICK ERROR at ndiv=$n: $(dmesg | grep '535600e1' | tail -2 | tr '\n' ' ')"
    rc=6; break
  fi
  if dmesg | grep -q "535600f1"; then
    mark "runtime-start retry at ndiv=$n (nonfatal): $(dmesg | grep '535600f1' | tail -2 | tr '\n' ' ')"
  fi
  if dmesg | grep -qE 'Xid|AER'; then
    mark "FAULT at ndiv=$n: stop ladder"
    rc=4; break
  fi
done

mark "final notes: $(notes)"
mark "final alarm: $(dmesg | grep -E '414300ff|Xid|AER' | tail -3 | tr '\n' ' ')"
mark "final port power: $(dmesg | grep -E 'GV100 PMU power' | tail -12 | tr '\n' '|')"
mark "final port volt: $(dmesg | grep -E 'GV100 PMU VOLT|PMU CMDSTEP|PMU RXFAIL' | tail -12 | tr '\n' '|')"

# Teardown: the fork first, never the stock rebind (known kernel NULL deref).
timeout 60 sh -c "echo $BDF > /sys/bus/pci/drivers/nvidia_rs/unbind" 2>/dev/null
mark "unbind rs rc=$?"
rmmod nvidia_rs 2>/dev/null; mark "rmmod rs rc=$?"
if dmesg | grep -q "414300ff dead0007"; then
  mark "DEAD0007 after rs unload: no stock rebind, no warm reboot; cold boot required"
  exit 3
fi
mark "stock rebind disabled (known kernel NULL deref): GPU1 stays unbound; cold boot required to restore"
mark "W24 end rc=$rc"
exit $rc
