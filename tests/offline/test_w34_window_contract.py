#!/usr/bin/env python3
"""Offline contract tests for the W34 staged windows.

Covers the W34 review findings without any hardware access:

  * the stage wrappers pin PMU_COPYOUT=0, VOLT_PROBE=0, NDIV/NDIVS (74 for
    stages 1/2, 184 for stage 3) and export OPEN_TRACE/W34_STAGE;
  * w26 forwards OPEN_TRACE into the w24 `sudo env` call and propagates the
    stage verdict rc while keeping its older exit semantics without
    W34_STAGE;
  * w24 stops on an insmod failure, records the launcher's real exit status
    instead of the old `timeout ... | tail` masking, and stops before the
    BAR3 surface read and the ladder on that failure;
  * tools/w34-verdict.py is fail-closed and stage-aware.

Every executed script is a temp copy with all absolute paths rewritten into
the fixture and a stub PATH; the stubs never touch a device, sysfs GPU node,
service, module, network or the real driver tools.  Stage wrappers run with
a fake `sh` that only prints the intended environment and never execs w26.
"""
from __future__ import annotations

import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
W24 = ROOT / "tools/w24-args.sh"
W26 = ROOT / "tools/w26-window.sh"
STAGES = {
    1: ROOT / "tools/w34-stage1-window.sh",
    2: ROOT / "tools/w34-stage2-window.sh",
    3: ROOT / "tools/w34-stage3-window.sh",
}
VERDICT = ROOT / "tools/w34-verdict.py"


def write_exec(path: Path, body: str) -> None:
    path.write_text(body)
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def patch(text: str, old: str, new: str) -> str:
    if old not in text:
        raise AssertionError(f"rewrite target missing (script drifted?): {old!r}")
    return text.replace(old, new)


# ---------------------------------------------------------------------------
# 1. Stage-wrapper pins: a fake `sh` prints the environment the wrapper hands
#    to w26 and never executes the real w26.
# ---------------------------------------------------------------------------
FAKE_SH = """#!/bin/sh
echo "FAKE_SH_ARG=$1"
for name in PMU_COPYOUT VOLT_PROBE NDIV NDIVS OPEN_TRACE W34_STAGE \\
PORT_MODE V100_PMU_SEED PMU_POWER VOLT_GROUPS VOLT_INIT P0_VOLT_UV \\
SSMD_PROBE INIT_TOLERANT VFE_ENABLE VFE_INVALIDATE LATE_UNIT0C \\
PRE_UNIT0C VOLT_EARLY VOLT_SET_LATE VOLT_AUTO INIT_GROUPS; do
  eval "value=\\${$name:-UNSET}"
  echo "$name=$value"
done
"""

HOSTILE_ENV = {
    "PMU_COPYOUT": "1", "VOLT_PROBE": "1", "NDIV": "184", "NDIVS": "184",
    "OPEN_TRACE": "0", "W34_STAGE": "9", "PORT_MODE": "0",
    "V100_PMU_SEED": "1", "PMU_POWER": "0", "VOLT_GROUPS": "0",
    "VOLT_INIT": "0", "P0_VOLT_UV": "768750", "SSMD_PROBE": "1",
    "INIT_TOLERANT": "0", "VFE_ENABLE": "1", "VFE_INVALIDATE": "1",
    "LATE_UNIT0C": "0", "PRE_UNIT0C": "0", "VOLT_EARLY": "0",
    "VOLT_SET_LATE": "0", "VOLT_AUTO": "0", "INIT_GROUPS": "0",
}


class TestStageWrapperPins(unittest.TestCase):
    def pins(self, wrapper: Path) -> dict[str, str]:
        with tempfile.TemporaryDirectory() as raw:
            fake_bin = Path(raw) / "fake-bin"
            fake_bin.mkdir()
            write_exec(fake_bin / "sh", FAKE_SH)
            env = {k: v for k, v in os.environ.items() if k not in HOSTILE_ENV}
            env.update(HOSTILE_ENV)
            env["PATH"] = str(fake_bin)
            res = subprocess.run(
                ["/bin/sh", str(wrapper)], env=env,
                capture_output=True, text=True, timeout=30,
            )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        lines = res.stdout.splitlines()
        self.assertTrue(lines, "wrapper produced no output")
        self.assertEqual(lines[0], f"FAKE_SH_ARG={W26}",
                         "the wrapper no longer execs the real w26 path")
        pins: dict[str, str] = {}
        for line in lines[1:]:
            key, _, value = line.partition("=")
            pins[key] = value
        return pins

    def test_stage1_pins_win_over_ambient_env(self) -> None:
        pins = self.pins(STAGES[1])
        for key, want in {
            "PMU_COPYOUT": "0", "VOLT_PROBE": "0", "NDIV": "74",
            "NDIVS": "74", "OPEN_TRACE": "1", "W34_STAGE": "1",
            "PORT_MODE": "1", "V100_PMU_SEED": "0", "PMU_POWER": "0",
            "VOLT_GROUPS": "0", "VOLT_INIT": "0", "P0_VOLT_UV": "0",
            "INIT_GROUPS": "0", "VOLT_EARLY": "0", "VOLT_SET_LATE": "0",
            "VOLT_AUTO": "0",
        }.items():
            self.assertEqual(pins.get(key), want, f"{key}: {pins}")

    def test_stage2_pins_win_over_ambient_env(self) -> None:
        pins = self.pins(STAGES[2])
        for key, want in {
            "PMU_COPYOUT": "0", "VOLT_PROBE": "0", "NDIV": "74",
            "NDIVS": "74", "OPEN_TRACE": "1", "W34_STAGE": "2",
            "PORT_MODE": "1", "V100_PMU_SEED": "0", "PMU_POWER": "1",
            "VOLT_GROUPS": "1", "VOLT_INIT": "1", "P0_VOLT_UV": "768750",
            "VOLT_SET_LATE": "0", "VOLT_AUTO": "0",
        }.items():
            self.assertEqual(pins.get(key), want, f"{key}: {pins}")

    def test_stage3_pins_win_over_ambient_env(self) -> None:
        pins = self.pins(STAGES[3])
        for key, want in {
            "PMU_COPYOUT": "0", "VOLT_PROBE": "0", "NDIV": "184",
            "NDIVS": "184", "OPEN_TRACE": "1", "W34_STAGE": "3",
            "PMU_POWER": "1", "VOLT_GROUPS": "1", "VOLT_INIT": "1",
            "P0_VOLT_UV": "781250", "VOLT_SET_LATE": "0", "VOLT_AUTO": "0",
        }.items():
            self.assertEqual(pins.get(key), want, f"{key}: {pins}")


# ---------------------------------------------------------------------------
# 2. w34-verdict.py: pure-parser tests against fixture captures.
# ---------------------------------------------------------------------------
def note(code: int, value: int) -> str:
    return f"[ 1.000000] nvidia_rs 0000:03:00.0: bringup note {code:08x} {value:08x}\n"


def open_trace_notes() -> str:
    return "".join(note(0x4C4700F0, step) for step in (0x07, 0x08, 0x09, 0x0A, 0x0B))


def power_lines() -> str:
    # The pinned build refuses this board's multi-type-2 PWR_DEVICE table
    # (#526): the shape lookup fails before any command, so stage 2 logs
    # a=0xffff and stage 7 logs zero commands.  No stage 3/4/5 follows.
    return (
        "[ 1.1] nvidia_rs: GV100 PMU power gpu=0x00000300 stage=2 a=0xffff b=0x0 c=0x0\n"
        "[ 1.9] nvidia_rs: GV100 PMU power gpu=0x00000300 stage=7 a=0x0 b=0x0 c=0x0\n"
    )


def power_halt_lines() -> str:
    return "[ 1.9] nvidia_rs: GV100 PMU power gpu=0x00000300 stage=6 a=0x1bad b=0x75fc c=0xc1dc\n"


def volt_line(target_uv: int) -> str:
    return (
        f"[ 2.0] nvidia_rs: GV100 PMU VOLT gpu=0x00000300 load=0x0 get=0x0 set=0x0 "
        f"uv=718750->{target_uv} period=160 vid0_pwm1=0x43->0x4d\n"
    )


def boost_1380_line() -> str:
    return "[ 3.0] nvidia_rs: GV100 P0 boost active: GPC 555.0 -> 1380.0 MHz, XBAR 1380.0 MHz, VID duty 77 (0x4d)\n"


def fallback_lines() -> str:
    # Post-wait fallback after the callback took the VBIOS: 0116=0 and a
    # stage-1 a=8 line are expected noise on stages 2/3.
    return note(0x504D0116, 0) + "[ 2.1] nvidia_rs: GV100 PMU power gpu=0x00000300 stage=1 a=0x8 b=0x0 c=0x0\n"


GOOD_STAGE1 = (
    open_trace_notes()
    + note(0x504D0110, 1)
    + note(0x504D0116, 1)
    + power_lines()
)

GOOD_STAGE2 = (
    open_trace_notes()
    + note(0x504D0110, 1)
    + note(0x504D0111, 768750)
    + note(0x504D0112, 0)
    + note(0x504D0116, 1)
    + power_lines()
    + note(0x504D0113, 768750)
    + note(0x504D0114, 3)
    + note(0x504D0115, 768750)
    + volt_line(768750)
    + fallback_lines()
)

GOOD_STAGE3 = (
    open_trace_notes()
    + note(0x504D0110, 1)
    + note(0x504D0111, 781250)
    + note(0x504D0112, 0)
    + note(0x504D0116, 1)
    + power_lines()
    + note(0x504D0113, 781250)
    + note(0x504D0114, 3)
    + note(0x504D0115, 781250)
    + volt_line(781250)
    + fallback_lines()
    + boost_1380_line()
)

HALT_NOTE = note(0x504D0063, 0x200)
XID_LINE = "[ 4.0] NVRM: Xid (PCI:0000:03:00): 48, pid=1, name=nvidia-smi\n"
AER_LINE = "[ 4.0] pcieport 0000:00:01.0: AER: Corrected error received: 0000:03:00.0\n"
DEAD_LINE = "[ 4.0] nvidia_rs 0000:03:00.0: bringup note 414300ff dead0007\n"


class TestW34VerdictParser(unittest.TestCase):
    def run_verdict(self, stage, content: str, *, raw: bytes | None = None):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "capture.log"
            path.write_bytes(content.encode() if raw is None else raw)
            res = subprocess.run(
                [sys.executable, str(VERDICT), "--stage", str(stage), str(path)],
                capture_output=True, text=True, timeout=30,
            )
        return res

    def assert_fail(self, stage, content: str, needle: str, *, raw: bytes | None = None) -> None:
        res = self.run_verdict(stage, content, raw=raw)
        out = res.stdout + res.stderr
        self.assertNotEqual(res.returncode, 0, out)
        self.assertIn(needle, out, out)

    def assert_pass(self, stage, content: str) -> None:
        res = self.run_verdict(stage, content)
        out = res.stdout + res.stderr
        self.assertEqual(res.returncode, 0, out)
        self.assertIn("PASS", out, out)

    def test_good_captures_pass_each_stage(self) -> None:
        self.assert_pass(1, GOOD_STAGE1)
        self.assert_pass(2, GOOD_STAGE2)
        self.assert_pass(3, GOOD_STAGE3)

    def test_stage1_rejects_callback_markers(self) -> None:
        polluted = GOOD_STAGE1 + note(0x504D0111, 768750) + note(0x504D0114, 3)
        self.assert_fail(1, polluted, "504d0111")
        self.assert_fail(1, GOOD_STAGE1 + volt_line(768750), "no VOLT evidence")

    def test_stage1_requires_vbios_marker_value_one(self) -> None:
        self.assert_fail(1, GOOD_STAGE1.replace(note(0x504D0116, 1), note(0x504D0116, 0)),
                         "504d0116")

    def test_missing_open_trace_step_fails(self) -> None:
        truncated = GOOD_STAGE2.replace(note(0x4C4700F0, 0x0B), "")
        self.assert_fail(2, truncated, "0x0b")

    def test_missing_power_stage7_fails(self) -> None:
        no_summary = GOOD_STAGE2.replace(power_lines(), power_lines().replace(
            "[ 1.9] nvidia_rs: GV100 PMU power gpu=0x00000300 stage=7 a=0x0 b=0x0 c=0x0\n", ""))
        self.assert_fail(2, no_summary, "stage-7")

    def test_missing_shape_refusal_fails(self) -> None:
        no_shape = GOOD_STAGE2.replace(power_lines(), power_lines().replace(
            "[ 1.1] nvidia_rs: GV100 PMU power gpu=0x00000300 stage=2 a=0xffff b=0x0 c=0x0\n", ""))
        self.assert_fail(2, no_shape, "stage=2")

    def test_group_activity_fails_the_pinned_verdict(self) -> None:
        extra = GOOD_STAGE2 + "[ 1.2] nvidia_rs: GV100 PMU power gpu=0x00000300 stage=4 a=0x1 b=0x0 c=0x60\n"
        self.assert_fail(2, extra, "stage 3-5")

    def test_power_stage6_with_clean_tail_still_fails(self) -> None:
        # The halt is early; the rest of the capture is the clean golden set.
        self.assert_fail(2, power_halt_lines() + GOOD_STAGE2, "stage=6")

    def test_halt_note_with_clean_tail_still_fails(self) -> None:
        self.assert_fail(2, HALT_NOTE + GOOD_STAGE2, "504d0063")

    def test_xid_aer_dead0007_fail_even_after_clean_evidence(self) -> None:
        self.assert_fail(2, GOOD_STAGE2 + XID_LINE, "Xid")
        self.assert_fail(2, GOOD_STAGE2 + AER_LINE, "AER")
        self.assert_fail(3, GOOD_STAGE3 + DEAD_LINE, "dead0007")

    def test_stage2_volt_evidence_must_be_exact(self) -> None:
        self.assert_fail(2, GOOD_STAGE2.replace(note(0x504D0113, 768750), ""),
                         "504d0113")
        self.assert_fail(2, GOOD_STAGE2.replace(note(0x504D0112, 0), ""),
                         "504d0112")
        self.assert_fail(2, GOOD_STAGE2.replace(note(0x504D0114, 3), note(0x504D0114, 2)),
                         "504d0114")
        self.assert_fail(2, GOOD_STAGE2.replace(note(0x504D0115, 768750), note(0x504D0115, 718750)),
                         "504d0115")
        self.assert_fail(2, GOOD_STAGE2.replace(volt_line(768750), volt_line(781250)),
                         "VOLT line")
        self.assert_fail(2, GOOD_STAGE2.replace(note(0x504D0113, 768750), note(0x504D0113, 781250)),
                         "504d0113")

    def test_stage3_requires_the_1380_boost(self) -> None:
        self.assert_fail(3, GOOD_STAGE3.replace(boost_1380_line(), ""), "1380")

    def test_missing_empty_and_truncated_captures_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            missing = str(Path(td) / "absent.log")
            res = subprocess.run(
                [sys.executable, str(VERDICT), "--stage", "2", missing],
                capture_output=True, text=True, timeout=30,
            )
            self.assertNotEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assert_fail(2, "", "empty")
        self.assert_fail(2, GOOD_STAGE2, "truncated", raw=GOOD_STAGE2.encode()[:-1])

    def test_invalid_stage_is_refused(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "capture.log"
            path.write_text(GOOD_STAGE2)
            res = subprocess.run(
                [sys.executable, str(VERDICT), "--stage", "4", str(path)],
                capture_output=True, text=True, timeout=30,
            )
            self.assertNotEqual(res.returncode, 0, res.stdout + res.stderr)


# ---------------------------------------------------------------------------
# 3. w24 fail-stop: temp copy, rewritten paths, stub PATH.
# ---------------------------------------------------------------------------
STAMP = "20261207-000000"

W24_ALLOWED_COMMANDS = {
    "date", "sync", "uptime", "sha256sum", "cut", "nvidia-smi", "tr",
    "lsmod", "grep", "systemctl", "cp", "sleep", "insmod", "timeout",
    "python3", "sudo", "tail", "awk", "rmmod", "dmesg",
}
W26_ALLOWED_COMMANDS = {
    "date", "sync", "uptime", "sudo", "curl", "lsmod", "readlink",
    "nvidia-smi", "timeout", "tr", "seq", "sleep", "grep", "tail", "python3",
}

DMESG_FIXTURE = (
    "[ 1.0] nvidia_rs 0000:03:00.0: bringup note 535600e5 80000056\n"
    "[ 2.0] nvidia_rs: GV100 PMU power gpu=0x00000300 stage=7 a=0x0 b=0x0 c=0x0\n"
)


class Harness:
    """Common temp layout + stub helpers.  Nothing here touches the host."""

    def __init__(self, root: Path, allowed: set[str]) -> None:
        self.root = root
        self.allowed = allowed
        self.repo = root / "repo"
        self.qa = root / "qa"
        # Named without a `/sys/` substring so the rewrite guard below stays
        # meaningful for host paths.
        self.sysdir = root / "fixture-sysfs"
        self.bin = root / "bin"
        self.trace_path = root / "trace"
        for directory in (self.repo, self.qa, self.sysdir, self.bin):
            directory.mkdir(parents=True, exist_ok=True)

    def stub(self, name: str, body: str, *, trace: bool = True) -> None:
        prefix = f"printf '%s %s\\n' '{name}' \"$*\" >> \"$STUB_TRACE\"\n" if trace else ""
        write_exec(self.bin / name, "#!/bin/sh\n" + prefix + body + "\n")

    def passthrough(self, name: str, real: str) -> None:
        self.stub(name, f'exec {real} "$@"')

    def env(self, **extra: str) -> dict[str, str]:
        env = {"PATH": str(self.bin), "STUB_TRACE": str(self.trace_path)}
        env.update(extra)
        return env

    def trace(self) -> str:
        return self.trace_path.read_text() if self.trace_path.exists() else ""

    def traced_commands(self) -> set[str]:
        return {
            line.split(" ", 1)[0]
            for line in self.trace().splitlines()
            if line and not line.startswith(("BAR3-", "UNKNOWN-"))
        }

    def assert_no_unknown_command(self, log: str) -> None:
        if "not found" in log.lower():
            raise AssertionError(f"a command escaped the stub PATH:\n{log}")
        if "UNKNOWN-PYTHON3" in log:
            raise AssertionError(f"an unscripted python3 call ran:\n{log}")
        unknown = self.traced_commands() - self.allowed
        if unknown:
            raise AssertionError(
                f"commands outside the stub allowlist: {unknown}\n{self.trace()}"
            )


class W24Harness(Harness):
    def __init__(self, root: Path, *, insmod_rc: int = 0, launch_rc: int = 0,
                 teardown_rc: int = 0) -> None:
        super().__init__(root, W24_ALLOWED_COMMANDS)
        self.dmesg_file = root / "dmesg.fixture"
        self.dmesg_file.write_text(DMESG_FIXTURE)
        self.trace_path.touch()
        fw = root / "fw"
        fw.mkdir()
        self.seed = fw / "seed.bin"
        self.guard = root / "guard.sh"
        write_exec(self.guard, "#!/bin/sh\nexit 0\n")
        (self.repo / "analysis" / "closed-driver-580").mkdir(parents=True)
        (self.repo / "analysis" / "closed-driver-580" / "seed-w14.bin").write_bytes(b"seed")
        self.script = root / "w24-args.sh"
        self.script.write_text(self._rewrite(W24.read_text()))
        self.insmod_rc, self.launch_rc, self.teardown_rc = insmod_rc, launch_rc, teardown_rc
        self._stubs()

    def _rewrite(self, text: str) -> str:
        text = patch(text, "/home/master/.cache/driver-qa", str(self.qa))
        text = patch(text, "cd /home/master/nvdriver-voyager", f"cd {self.repo}")
        text = patch(text, "/lib/firmware/nvidia-rs/pmu-seed/0000-03-00.0.bin", str(self.seed))
        text = patch(text, "/home/master/sm70-guard.sh", str(self.guard))
        text = patch(text, "/sys/bus/pci/drivers/nvidia/unbind", str(self.sysdir / "nvidia-unbind"))
        text = patch(text, "/sys/bus/pci/drivers/nvidia_rs/unbind", str(self.sysdir / "nvidia_rs-unbind"))
        text = patch(text, "/sys/module/nvidia_rs/parameters/v100_vf_ndiv", str(self.sysdir / "v100_vf_ndiv"))
        text = patch(text, "/sys/bus/pci/devices/0000:03:00.0/resource3", str(self.sysdir / "resource3"))
        for banned in ("/home/master", "/sys/", "/lib/firmware"):
            if banned in text:
                raise AssertionError(f"host path left in rewritten w24: {banned}")
        return text

    def _stubs(self) -> None:
        self.stub("date", f'echo "{STAMP}"')
        self.stub("sync", "exit 0")
        self.stub("sleep", "exit 0")
        self.stub("uptime", 'echo "2026-12-07 00:00:00"')
        self.stub("sha256sum", 'echo "0000000000000000000000000000000000000000000000000000000000000000  stub"')
        for tool in ("cut", "grep", "tail", "tr", "awk", "cp"):
            self.passthrough(tool, f"/usr/bin/{tool}")
        self.stub("lsmod", 'echo "nvidia 100 1"')
        self.stub("dmesg", 'exec /bin/cat "$STUB_DMESG"')
        self.stub("sudo", (
            'case "$*" in\n'
            '  *dmesg*)\n'
            '    case "$*" in *-C*) exit 0 ;; *) exec /bin/cat "$STUB_DMESG" ;; esac ;;\n'
            'esac\n'
            "exit 0"
        ))
        self.stub("systemctl", "exit 0")
        self.stub("nvidia-smi", (
            'case "$*" in\n'
            '  *memory.used*) echo "0" ;;\n'
            '  *ecc.errors*) echo "0, 0" ;;\n'
            '  *) echo "" ;;\n'
            'esac'
        ))
        self.stub("modprobe", "exit 0")
        self.stub("insmod", 'exit "${STUB_INSMOD_RC:-0}"')
        self.stub("rmmod", "exit 0")
        self.stub("timeout", (
            'case "$*" in\n'
            '  *rmapi_namespace_launcher.py*) exit "${STUB_LAUNCH_RC:-0}" ;;\n'
            'esac\n'
            "while [ $# -gt 0 ]; do\n"
            '  case "$1" in -k) shift 2 ;; [0-9]*) shift ;; *) break ;; esac\n'
            "done\n"
            'if [ "${STUB_TEARDOWN_RC:-0}" -ne 0 ]; then exit "$STUB_TEARDOWN_RC"; fi\n'
            'case "$1" in\n'
            '  sh) shift; exec /bin/sh "$@" ;;\n'
            '  *) exec "$@" ;;\n'
            'esac'
        ))
        self.stub("python3", (
            'case "$1" in\n'
            '  -) echo "BAR3-HEREDOC" >> "$STUB_TRACE"; exec /bin/cat >/dev/null ;;\n'
            'esac\n'
            'echo "UNKNOWN-PYTHON3 $*" >> "$STUB_TRACE"\n'
            "exit 127"
        ))

    def run(self):
        return subprocess.run(
            ["/bin/sh", str(self.script)], cwd=str(self.repo),
            env=self.env(STUB_DMESG=str(self.dmesg_file),
                         STUB_INSMOD_RC=str(self.insmod_rc),
                         STUB_LAUNCH_RC=str(self.launch_rc),
                         STUB_TEARDOWN_RC=str(self.teardown_rc)),
            capture_output=True, text=True, timeout=60,
        )

    def log_text(self) -> str:
        log = self.qa / f"w24-{STAMP}.log"
        return log.read_text() if log.exists() else ""


class TestW24FailStop(unittest.TestCase):
    def test_insmod_failure_stops_before_first_open(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            h = W24Harness(Path(raw), insmod_rc=1)
            res = h.run()
            log = h.log_text()
            self.assertEqual(res.returncode, 1, log)
            self.assertIn("STOP: insmod failed rc=1", log)
            self.assertNotIn("rmapi_namespace_launcher", h.trace())
            self.assertNotIn("BAR3-HEREDOC", h.trace())
            self.assertFalse((h.sysdir / "v100_vf_ndiv").exists())
            h.assert_no_unknown_command(log)

    def test_launcher_failure_is_recorded_and_stops_before_bar3_and_ladder(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            h = W24Harness(Path(raw), launch_rc=7)
            res = h.run()
            log = h.log_text()
            self.assertEqual(res.returncode, 7, log)
            # The real rc reached the log: the old `timeout ... | tail`
            # pipeline always reported tail's 0 here.
            self.assertIn("launcher rc=7", log)
            self.assertIn("STOP: first open failed rc=7", log)
            self.assertNotIn("BAR3-HEREDOC", h.trace())
            self.assertFalse((h.sysdir / "v100_vf_ndiv").exists())
            # Launcher output went to its own capture file, not a pipeline.
            self.assertTrue((h.qa / f"w24-launcher-{STAMP}.out").exists())
            # Teardown ran: unbind returned, module removed, no stock rebind.
            self.assertEqual((h.sysdir / "nvidia_rs-unbind").read_text(), "0000:03:00.0\n")
            self.assertIn("rmmod nvidia_rs", h.trace())
            h.assert_no_unknown_command(log)

    def test_first_failure_wins_over_cleanup_failure(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            h = W24Harness(Path(raw), launch_rc=7, teardown_rc=5)
            res = h.run()
            log = h.log_text()
            self.assertEqual(res.returncode, 7, log)
            self.assertIn("unbind rs rc=5", log)
            self.assertIn("STOP: first open failed rc=7", log)
            h.assert_no_unknown_command(log)

    def test_success_path_reaches_bar3_and_ladder(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            h = W24Harness(Path(raw))
            res = h.run()
            log = h.log_text()
            self.assertEqual(res.returncode, 0, log)
            self.assertIn("launcher rc=0", log)
            self.assertIn("BAR3-HEREDOC", h.trace())
            self.assertEqual((h.sysdir / "v100_vf_ndiv").read_text().strip(), "74")
            self.assertIn("W24 end rc=0", log)
            h.assert_no_unknown_command(log)


# ---------------------------------------------------------------------------
# 4. w26 contract: OPEN_TRACE forwarding + stage verdict rc propagation.
# ---------------------------------------------------------------------------
class W26Harness(Harness):
    def __init__(self, root: Path) -> None:
        super().__init__(root, W26_ALLOWED_COMMANDS)
        self.dmesg_file = root / "dmesg.fixture"
        self.dmesg_file.write_text(DMESG_FIXTURE)
        self.sysdir.mkdir(exist_ok=True)
        self.trace_path.touch()
        text = patch(W26.read_text(), "/home/master/.cache/driver-qa", str(self.qa))
        text = patch(text, "cd /home/master/nvdriver-voyager", f"cd {self.repo}")
        text = patch(text, "/sys/bus/pci/devices/", str(self.sysdir) + "/")
        for banned in ("/home/master", "/sys/", "/lib/firmware"):
            if banned in text:
                raise AssertionError(f"host path left in rewritten w26: {banned}")
        self.script = root / "w26-window.sh"
        self.script.write_text(text)
        self._stubs()

    def _stubs(self) -> None:
        self.stub("date", f'echo "{STAMP}"')
        self.stub("sync", "exit 0")
        self.stub("sleep", "exit 0")
        self.stub("uptime", 'echo "2026-12-07 00:00:00"')
        self.stub("seq", "echo 1")
        self.stub("lsmod", "exit 0")
        self.stub("readlink", "echo /sys/bus/pci/drivers/nvidia")
        self.stub("nvidia-smi", 'echo "${STUB_GPU_USED:-0}"')
        self.stub("curl", "exit 0")
        for tool in ("tr", "grep", "tail"):
            self.passthrough(tool, f"/usr/bin/{tool}")
        self.stub("sudo", (
            'case "$*" in\n'
            '  *w24-args.sh*) exit "${STUB_W24_RC:-0}" ;;\n'
            '  *systemctl*) exit "${STUB_SYSTEMCTL_RC:-0}" ;;\n'
            '  *dmesg*) exec /bin/cat "$STUB_DMESG" ;;\n'
            'esac\n'
            "exit 0"
        ))
        self.stub("timeout", (
            "while [ $# -gt 0 ]; do\n"
            '  case "$1" in [0-9]*) shift ;; *) break ;; esac\n'
            "done\n"
            'exec "$@"'
        ))
        self.stub("python3", (
            'case "$1" in\n'
            '  *w34-verdict.py) exit "${STUB_VERDICT_RC:-0}" ;;\n'
            '  *w26-verdict.py) exit "${STUB_W26_VERDICT_RC:-0}" ;;\n'
            'esac\n'
            'echo "UNKNOWN-PYTHON3 $*" >> "$STUB_TRACE"\n'
            "exit 127"
        ))

    def run(self, *, w34_stage: str | None = None, open_trace: str | None = None,
            w24_rc: int = 0, verdict_rc: int = 0, w26_verdict_rc: int = 0):
        env = self.env(STUB_DMESG=str(self.dmesg_file), STUB_W24_RC=str(w24_rc),
                       STUB_VERDICT_RC=str(verdict_rc),
                       STUB_W26_VERDICT_RC=str(w26_verdict_rc))
        if w34_stage is not None:
            env["W34_STAGE"] = w34_stage
        if open_trace is not None:
            env["OPEN_TRACE"] = open_trace
        return subprocess.run(
            ["/bin/sh", str(self.script)], cwd=str(self.repo), env=env,
            capture_output=True, text=True, timeout=60,
        )

    def log_text(self) -> str:
        log = self.qa / f"w26-window-{STAMP}.log"
        return log.read_text() if log.exists() else ""

    def w24_env_line(self) -> str:
        lines = [line for line in self.trace().splitlines() if "w24-args.sh" in line]
        if len(lines) != 1:
            raise AssertionError(f"expected exactly one w24 invocation:\n{self.trace()}")
        return lines[0]


class TestW26Contract(unittest.TestCase):
    def test_w24_env_line_forwards_open_trace_and_knobs(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            h = W26Harness(Path(raw))
            res = h.run(w34_stage="2", open_trace="1")
            log = h.log_text()
            self.assertEqual(res.returncode, 0, log)
            line = h.w24_env_line()
            for token in ("NDIVS=74", "NDIV=74", "OPEN_TRACE=1",
                          "PMU_COPYOUT=0", "VOLT_PROBE=0", "PORT_MODE=0"):
                self.assertIn(token, line)
            h.assert_no_unknown_command(log)

    def test_stage_verdict_runs_and_rc_propagates(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            h = W26Harness(Path(raw))
            res = h.run(w34_stage="2", verdict_rc=1)
            log = h.log_text()
            self.assertEqual(res.returncode, 1, log)
            verdict_lines = [line for line in h.trace().splitlines() if "w34-verdict.py" in line]
            self.assertEqual(len(verdict_lines), 1, h.trace())
            self.assertIn("--stage 2", verdict_lines[0])
            self.assertIn(str(h.qa / f"w26-dmesg-{STAMP}.log"), verdict_lines[0])
            self.assertTrue((h.qa / f"w26-dmesg-{STAMP}.log").is_file())
            self.assertIn("W34 stage 2 verdict rc=1", log)
            self.assertIn("W26 window end rc=1", log)
            h.assert_no_unknown_command(log)

    def test_stage_verdict_is_stage3_aware(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            h = W26Harness(Path(raw))
            res = h.run(w34_stage="3", verdict_rc=3)
            self.assertEqual(res.returncode, 3, h.log_text())
            self.assertIn("--stage 3", h.trace())

    def test_first_failure_wins_over_verdict_failure(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            h = W26Harness(Path(raw))
            res = h.run(w34_stage="2", w24_rc=6, verdict_rc=1)
            self.assertEqual(res.returncode, 6, h.log_text())
            self.assertIn("w24 rc=6", h.log_text())

    def test_no_w34_stage_preserves_older_exit_semantics(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            h = W26Harness(Path(raw))
            res = h.run(w24_rc=6, verdict_rc=1)
            log = h.log_text()
            self.assertEqual(res.returncode, 6, log)
            self.assertNotIn("w34-verdict.py", h.trace())
            self.assertIn("W26 window end rc=6", log)

    def test_no_w34_stage_clean_run_exits_zero(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            h = W26Harness(Path(raw))
            res = h.run()
            log = h.log_text()
            self.assertEqual(res.returncode, 0, log)
            self.assertIn("w26-verdict.py", h.trace())
            self.assertNotIn("w34-verdict.py", h.trace())
            h.assert_no_unknown_command(log)


# ---------------------------------------------------------------------------
# 5. Syntax sanity for every touched script.
# ---------------------------------------------------------------------------
class TestShellSyntax(unittest.TestCase):
    def test_scripts_parse_and_verdict_compiles(self) -> None:
        for script in (W24, W26, *STAGES.values()):
            res = subprocess.run(["sh", "-n", str(script)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"{script}: {res.stderr}")
        res = subprocess.run(
            [sys.executable, "-m", "py_compile", str(VERDICT)],
            capture_output=True, text=True,
        )
        self.assertEqual(res.returncode, 0, res.stderr)


if __name__ == "__main__":
    unittest.main()
