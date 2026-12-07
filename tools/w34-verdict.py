#!/usr/bin/env python3
"""Stage-aware, fail-closed W34 verdict from a saved dmesg capture.

Usage:
    w34-verdict.py --stage {1,2,3,4} <dmesg-capture>

Stage 4 is W-2a: the fixed shape gate posts the seven Perf/PMGR SETs and
stops at the refused PWR_DEVICE; the VOLT groups run with the SET gate 0
(`GV100 PMU VOLT ... set=0xffff`, `load=0x0`), and the SET RPC must be
absent.  Copy-outs stay off (no shape).  A VOLT group failure shows as
`load!=0` or a CMDSTEP (0x2d = the OBJVOLT gate); a halt/dead0007 fails as
in every stage.

`tools/w34-stage{1,2,3}-window.sh` each exercise one bring-up path through
`tools/w24-args.sh`; this verdict returns 0 only when the capture proves the
stage ran exactly as specified.  It is fail-closed:

  * a missing, empty or mid-line-truncated capture fails;
  * one error marker anywhere (a `bringup note 504d0063 00000200` PMU halt,
    a `GV100 PMU power ... stage=6` halt dump, `414300ff dead0007`, an Xid
    or an AER line) fails the verdict even when the later evidence is clean;
  * every expected marker must be present with its exact value: the
    open-trace steps 0x07..0x0b, the 504d_0110..0116 branch notes, the
    pinned PWR_DEVICE refusal (`stage=2 a=0xffff`, `stage=7 a=0x0` — this
    PCIe board's multi-type-2 table is refused by design, #526), the stage
    2/3 VOLT request/live/raised/init notes and the stage-3 1380 MHz boost.
  * any group/copy-out activity (`GV100 PMU power` stage 3/4/5) fails: the
    pinned build posts no power commands on this board, so new activity is
    a behavior change that must update this verdict deliberately.

Exit status: 0 pass, 1 verdict failure, 2 usage/capture error.
"""
from __future__ import annotations

import argparse
import re
import sys

NOTE_OPEN_TRACE = 0x4C4700F0
OPEN_TRACE_STEPS = (0x07, 0x08, 0x09, 0x0A, 0x0B)

NOTE_INIT_DONE_ENTRY = 0x504D_0110
NOTE_SEED_GATE_UV = 0x504D_0111
NOTE_POWER_POST = 0x504D_0112
NOTE_VOLT_REQUEST = 0x504D_0113
NOTE_VOLT_RAISED = 0x504D_0114
NOTE_VOLT_LIVE = 0x504D_0115
NOTE_VBIOS_PRESENT = 0x504D_0116

# Stage invariants.  `request_uv` is the `v100_p0_volt_uv` target the wrapper
# pins: the 504d_0113 marker and the `GV100 PMU VOLT` line must both show it.
# Every stage expects the pinned power-path refusal (`stage=2 a=0xffff`; this
# board's multi-type-2 PWR_DEVICE table is refused by design, #526) and zero
# power commands (`stage=7 a=0x0`).  Stage 3 adds the 184/1380 clock gate.
STAGES = {
    1: {"request_uv": None, "clock_1380": False},
    2: {"request_uv": 768750, "clock_1380": False},
    3: {"request_uv": 781250, "clock_1380": True},
    4: {"request_uv": 768750, "clock_1380": False},  # W-2a
}


def hexes(values: list[int]) -> str:
    return "[" + ", ".join(f"0x{v:x}" for v in values) + "]"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(
        description="Stage-aware fail-closed W34 dmesg verdict."
    )
    parser.add_argument("--stage", type=int, choices=(1, 2, 3, 4), required=True)
    parser.add_argument("capture", help="saved dmesg capture of the window")
    args = parser.parse_args(argv)
    stage = args.stage

    try:
        with open(args.capture, "rb") as handle:
            raw = handle.read()
    except OSError as exc:
        print(f"W34 stage {stage} verdict: FAIL (capture unreadable: {exc})")
        return 2
    if not raw:
        print(f"W34 stage {stage} verdict: FAIL (capture empty)")
        return 2
    if not raw.endswith(b"\n"):
        print(f"W34 stage {stage} verdict: FAIL (capture truncated mid-line)")
        return 2
    text = raw.decode("utf-8", "replace")

    # ---- emitters (read from src/nvidia/kernel/pmu_bringup.rs and
    # kernel-open/nvidia/gpu_owner.c): one dict code -> every value seen.
    notes: dict[int, list[int]] = {}
    for match in re.finditer(r"bringup note ([0-9a-f]{8}) ([0-9a-f]{8})", text):
        notes.setdefault(int(match.group(1), 16), []).append(int(match.group(2), 16))

    # `GV100 PMU power gpu=... stage=N a=... b=... c=...` (stages documented
    # above `runtime_pmu_power_bringup`); stage 6 is the halt dump.
    power: list[tuple[int, int, int, int]] = []
    for match in re.finditer(
        r"GV100 PMU power gpu=0x[0-9a-f]+ stage=(\d+) a=0x([0-9a-f]+) "
        r"b=0x([0-9a-f]+) c=0x([0-9a-f]+)",
        text,
    ):
        power.append(
            (int(match.group(1)), int(match.group(2), 16),
             int(match.group(3), 16), int(match.group(4), 16))
        )

    # `GV100 PMU VOLT gpu=... load=.. get=.. set=.. uv=boot->target ...`
    volt_raise: list[tuple[int, int, int, int, int]] = []
    for match in re.finditer(
        r"GV100 PMU VOLT gpu=0x[0-9a-f]+ load=0x([0-9a-f]+) get=0x([0-9a-f]+) "
        r"set=0x([0-9a-f]+) uv=(\d+)->(\d+)",
        text,
    ):
        volt_raise.append(
            (int(match.group(1), 16), int(match.group(2), 16),
             int(match.group(3), 16), int(match.group(4)), int(match.group(5)))
        )
    volt_skipped = bool(re.search(r"GV100 PMU VOLT skipped", text))

    # `GV100 P0 boost active: GPC <from> -> <to> MHz ...`; the stock point is
    # 184 NDIV = 1380.0 MHz (gv100_p0_boost::ndiv_to_khz).
    boost_1380 = bool(
        re.search(r"GV100 P0 boost active: GPC [0-9]+\.[0-9] -> 1380\.0 MHz", text)
    )

    # ---- error scan first: a clean tail may never erase an earlier error.
    errors: list[str] = []
    if re.search(r"bringup note 504d0063 00000200\b", text):
        errors.append("PMU halt dump (bringup note 504d0063 00000200)")
    if re.search(r"GV100 PMU power .*?stage=6\b", text):
        errors.append("power-path PMU halt dump (stage=6)")
    if re.search(r"414300ff dead0007", text):
        errors.append("414300ff dead0007 (ACR/WPR regions still set)")
    for lineno, line in enumerate(text.splitlines(), 1):
        if re.search(r"\bXid\b", line):
            errors.append(f"Xid line {lineno}: {line.strip()[:120]}")
        if re.search(r"\bAER\b", line):
            errors.append(f"AER line {lineno}: {line.strip()[:120]}")

    # ---- evidence checks.
    checks: list[tuple[bool, str, str]] = []

    def check(ok: bool, label: str, detail: str) -> None:
        checks.append((ok, label, detail))

    def values(code: int) -> list[int]:
        return notes.get(code, [])

    def require_all(code: int, want: int, label: str) -> None:
        vals = values(code)
        if not vals:
            check(False, label, f"note {code:08x} missing")
            return
        bad = [v for v in vals if v != want]
        detail = f"note {code:08x}={hexes(vals)}"
        if bad:
            detail += f", want 0x{want:x}"
        check(not bad, label, detail)

    def forbid(code: int, label: str) -> None:
        vals = values(code)
        check(not vals, label,
              f"note {code:08x} absent" if not vals
              else f"unexpected note {code:08x}={hexes(vals)}")

    steps = set(values(NOTE_OPEN_TRACE))
    missing_steps = [f"0x{step:02x}" for step in OPEN_TRACE_STEPS if step not in steps]
    check(not missing_steps, "open trace 0x07..0x0b",
          "missing " + ",".join(missing_steps) if missing_steps
          else f"all five steps present ({hexes(sorted(steps))})")

    shape = [entry for entry in power if entry[0] == 2]
    check(any((entry[1], entry[2], entry[3]) == (0xFFFF, 0, 0) for entry in shape),
          "PWR_DEVICE shape refused by design (stage=2 a=0xffff)",
          f"stage-2 lines {[(hex(e[1]), hex(e[2]), hex(e[3])) for e in shape]}"
          if shape else "stage-2 summary missing")

    require_all(NOTE_INIT_DONE_ENTRY, 1, "init_done entry 504d0110=1")

    if stage == 4:
        # W-2a: the fixed shape gate posts the seven Perf/PMGR SETs and stops
        # at the refused PWR_DEVICE (`emit`, #136); the VOLT groups run with
        # the SET gate 0, so the VOLT line must show set=0xffff and load=0.
        stage4 = [entry for entry in power if entry[0] == 4]
        want = {(n, 0, 0x60) for n in range(1, 8)}
        got = {(entry[1], entry[2], entry[3]) for entry in stage4}
        check(got == want,
              "seven Perf/PMGR SETs accepted (stage=4 a=1..7 b=0 c=0x60)",
              f"stage-4 {sorted(got)}")
        stage3 = [entry for entry in power if entry[0] == 3]
        check(any((e[1], e[2], e[3]) == (8, 4, 0) for e in stage3),
              "PWR_DEVICE refused by design (stage=3 a=8 b=4)",
              f"stage-3 {[(hex(e[1]), hex(e[2]), hex(e[3])) for e in stage3]}"
              if stage3 else "stage-3 line missing")
        stage7 = [entry for entry in power if entry[0] == 7]
        check(any((e[1], e[2], e[3]) == (7, 0, 0) for e in stage7),
              "power done at seven groups (stage=7 a=7)",
              f"stage-7 {[(hex(e[1]), hex(e[2]), hex(e[3])) for e in stage7]}"
              if stage7 else "stage-7 summary missing")
        copyout = [entry for entry in power if entry[0] == 5]
        check(not copyout, "no copy-out activity (stage=5 absent)",
              "none" if not copyout else f"unexpected {copyout}")
        require_all(NOTE_SEED_GATE_UV, 768750, "seed-gate override 504d0111")
        require_all(NOTE_POWER_POST, 0, "callback power marker 504d0112=0")
        require_all(NOTE_VOLT_REQUEST, 768750, "VOLT request 504d0113")
        require_all(NOTE_VOLT_RAISED, 2, "VOLT groups accepted (504d0114=2)")
        check(bool(values(NOTE_VOLT_LIVE)), "VOLT live note present",
              f"note {NOTE_VOLT_LIVE:08x}={hexes(values(NOTE_VOLT_LIVE))}")
        raised = [entry for entry in volt_raise
                  if entry[0] == 0 and entry[2] == 0xFFFF and entry[4] == 768750]
        check(bool(raised) and not volt_skipped,
              "VOLT groups ran, SET gated (set=0xffff, load=0x0, target 768750)",
              f"volt lines {volt_raise}" + (" skipped" if volt_skipped else ""))
        if not raised:
            gated = re.search(
                r"PMU CMDSTEP gpu=0x[0-9a-f]+ unit=0xe func=0x0 step=45 "
                r"status=0x", text)
            check(False, "OBJVOLT object gate blocked the group post"
                  if gated else "VOLT group evidence missing",
                  "CMDSTEP unit=0xe func=0x0 step=45" if gated
                  else "no `GV100 PMU VOLT` line and no 0x2d gate")
    elif stage == 1:
        # The callback gate is off: no seed-gate override, no power post from
        # init_done, no VOLT.  The fallback still posts the nine groups.
        stage7 = [entry for entry in power if entry[0] == 7]
        check(len(stage7) == 1 and (stage7[0][1], stage7[0][2], stage7[0][3]) == (0, 0, 0),
              "power stage-7 a=0x0 (zero commands posted)",
              f"stage-7 lines a={[hex(entry[1]) for entry in stage7]}"
              if stage7 else "stage-7 summary missing")
        posted = [entry for entry in power if entry[0] in (3, 4, 5)]
        check(not posted, "no group activity (power stage 3-5 absent)",
              "none" if not posted else f"unexpected {posted}")
        forbid(NOTE_SEED_GATE_UV, "no seed-gate marker 504d0111")
        forbid(NOTE_POWER_POST, "no callback power marker 504d0112")
        forbid(NOTE_VOLT_REQUEST, "no VOLT request 504d0113")
        forbid(NOTE_VOLT_RAISED, "no VOLT raised/init 504d0114")
        forbid(NOTE_VOLT_LIVE, "no VOLT live 504d0115")
        vbios = values(NOTE_VBIOS_PRESENT)
        check(1 in vbios, "VBIOS present (504d0116=1)",
              f"note {NOTE_VBIOS_PRESENT:08x}={hexes(vbios)}")
        check(not volt_raise and not volt_skipped, "no VOLT evidence",
              "none" if not (volt_raise or volt_skipped)
              else f"raise={volt_raise} skipped={volt_skipped}")
    else:
        stage7 = [entry for entry in power if entry[0] == 7]
        check(len(stage7) == 1 and (stage7[0][1], stage7[0][2], stage7[0][3]) == (0, 0, 0),
              "power stage-7 a=0x0 (zero commands posted)",
              f"stage-7 lines a={[hex(entry[1]) for entry in stage7]}"
              if stage7 else "stage-7 summary missing")
        posted = [entry for entry in power if entry[0] in (3, 4, 5)]
        check(not posted, "no group activity (power stage 3-5 absent)",
              "none" if not posted else f"unexpected {posted}")
        request = int(STAGES[stage]["request_uv"])
        require_all(NOTE_SEED_GATE_UV, request, "seed-gate override 504d0111")
        require_all(NOTE_POWER_POST, 0, "callback power post 504d0112=0")
        require_all(NOTE_VOLT_REQUEST, request, "VOLT request 504d0113")
        require_all(NOTE_VOLT_RAISED, 3, "VOLT raised+init 504d0114=3")
        require_all(NOTE_VOLT_LIVE, request, "VOLT live 504d0115")
        vbios = values(NOTE_VBIOS_PRESENT)
        check(1 in vbios, "VBIOS present (504d0116=1)",
              f"note {NOTE_VBIOS_PRESENT:08x}={hexes(vbios)}")
        # `raised` needs load==0 && set==0 && a duty rise, and a failed GET
        # only falls back to the boot rail before the same stepping, so the
        # GET status is not part of the raised/init evidence.
        raised = [entry for entry in volt_raise
                  if entry[0] == 0 and entry[2] == 0 and entry[4] == request]
        wrong = [entry for entry in volt_raise if entry[4] != request]
        check(bool(raised) and not wrong and not volt_skipped,
              "VOLT line load=0 set=0 target",
              f"raise targets={[entry[4] for entry in volt_raise]}"
              + (" skipped" if volt_skipped else ""))
        if STAGES[stage]["clock_1380"]:
            check(boost_1380, "achieved 1380.0 MHz clock",
                  "GV100 P0 boost active -> 1380.0" if boost_1380
                  else "no 1380.0 MHz P0 boost line")

    # ---- report.
    print(f"== W34 stage {stage} verdict: {args.capture} ==")
    if errors:
        print(f"errors: {len(errors)}")
        for error in errors:
            print(f"  - {error}")
    else:
        print("errors: none")
    for ok, label, detail in checks:
        print(f"{'OK  ' if ok else 'FAIL'} {label}: {detail}")
    failed = bool(errors) or any(not ok for ok, _, _ in checks)
    print(f"W34 stage {stage} verdict: {'FAIL' if failed else 'PASS'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
