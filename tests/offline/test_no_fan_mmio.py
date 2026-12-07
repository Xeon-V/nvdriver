#!/usr/bin/env python3
"""Guard: no live fan MMIO in this driver on GV100.

On GV100 the PMU firmware owns fan management (the 2026-12-06 Nouveau fan
patch documents the GV100 register block as distinct from Pascal's and the
hazard that unsynchronized PWM writes while the PMU manages the fan can zero
the duty and stop the fan). The fork's rule since the first bring-up has been
that the fan path stays untouched: `gpu::fan_cooler` keeps the state model and
the register helpers for the NVML surface, but no live path calls them; the
only callers are its own mock-register unit tests, and `thermal_power` /
`rmapi_engine` keep policy state only. The Pascal/GV100 raw fan offsets
(`0x10eb10`..`0x10eb24`, `0x118f00`) must not appear at all.

Scanned: `src/**/*.rs`, `kernel-open/**/*.c|h`. `fan_cooler.rs` is exempt for
the three register constants and the two helper definitions, and must still
contain them, so this guard cannot silently go vacuous if that file moves.
"""
from __future__ import annotations

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
FAN = ROOT / "src/nvidia/src/gpu/fan_cooler.rs"

SOURCES = sorted(
    list((ROOT / "src").rglob("*.rs"))
    + list((ROOT / "kernel-open").rglob("*.c"))
    + list((ROOT / "kernel-open").rglob("*.h"))
)

# Exact register constants and the two register helpers, matched with word
# boundaries so policy identifiers such as `NV_THERM_PWM0_PERIOD` or
# `NV_THERM_PWM1_HI` (thermal_power state fields) do not false-positive.
NAME_PATTERNS = [
    re.compile(r"\bNV_THERM_PWM0\b"),
    re.compile(r"\bNV_THERM_PWM1\b"),
    re.compile(r"\bNV_PMGR_TACH0\b"),
]
CALL_PATTERNS = [
    re.compile(r"\bapply_pwm_duty\s*\("),
    re.compile(r"\bread_tach_rpm\s*\("),
]
# Raw fan offsets, compared against underscores-stripped lowercase source
# (`0x0002_00e0` still matches `0x000200e0`).
OFFSETS = (
    ["0x000200e0", "0x000200e4", "0x0000e728", "0x118f00"]
    + [f"0x10eb{offset:02x}" for offset in range(0x10, 0x28, 4)]
)


def stripped(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace").lower().replace("_", "")


class FanMmioGuardTests(unittest.TestCase):
    def test_no_live_fan_mmio_outside_the_helper_module(self):
        hits = []
        for path in SOURCES:
            if path == FAN:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for pattern in NAME_PATTERNS + CALL_PATTERNS:
                if pattern.search(text):
                    hits.append(f"{path.relative_to(ROOT)}: {pattern.pattern}")
            lowered = stripped(path)
            for token in OFFSETS:
                if token in lowered:
                    hits.append(f"{path.relative_to(ROOT)}: {token}")
        self.assertEqual(hits, [], "fan PWM/tach register use outside "
                                   "src/nvidia/src/gpu/fan_cooler.rs")

    def test_helper_module_still_carries_the_definitions(self):
        self.assertIn(FAN, SOURCES)
        text = FAN.read_text(encoding="utf-8", errors="replace")
        missing = [
            pattern.pattern
            for pattern in NAME_PATTERNS + CALL_PATTERNS
            if not pattern.search(text)
        ]
        self.assertEqual(missing, [], "fan_cooler.rs lost its register "
                                      "constants/helpers")


if __name__ == "__main__":
    unittest.main()
