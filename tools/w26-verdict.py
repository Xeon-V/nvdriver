#!/usr/bin/env python3
"""Print the W25/W26 first-open verdict from a dmesg capture.

Usage: w26-verdict.py [dmesg-file]
Without a file, runs `sudo -n dmesg`.
"""
import re
import subprocess
import sys

if len(sys.argv) > 1:
    text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
else:
    text = subprocess.run(
        ["sudo", "-n", "dmesg"], capture_output=True, text=True, check=False
    ).stdout

notes = {}
first = {}
for m in re.finditer(r"bringup note ([0-9a-f]{8}) ([0-9a-f]{8})", text):
    key, value = int(m.group(1), 16), int(m.group(2), 16)
    notes[key] = value
    first.setdefault(key, value)

VF = 0x53560000
STOCK = [0x202FBF00, 0, 0, 0, 0, 0, 0, 0x04000000, 0, 0x20207A00, 0, 0]


def vf(off):
    return notes.get(VF + off)


def hx(value):
    return "None" if value is None else f"0x{value:08x}"


# The d0..d3 notes are logged twice: the early read in stock_vf_prepare
# (verifies the W25 host write) and the late read in stock_vf_begin
# (post-INIT state). W31 showed the late read can be zero after a completed
# INIT while the early read proves the write took; judge the W25 fix on the
# FIRST occurrence and report the late state separately.
header_early = [first.get(VF + 0xD0 + i) for i in range(4)]
header_late = [vf(0xD0), vf(0xD1), vf(0xD2), vf(0xD3)]
args = [vf(0x140 + i) for i in range(12)]

print("== W26 verdict ==")
print("header early d0..d3:", [hx(x) for x in header_early])
if header_early == [0x04000000, 0, 0, 0xC0]:
    print("W25 header         : OK (mapped VA 0x4000000)")
elif header_early == [0xFDB98000, 7, 0, 0xC0]:
    print("W25 header         : PHYSICAL (old W20 value)")
elif header_early == [None, None, None, None]:
    print("W25 header         : ABSENT (no early read)")
else:
    print("W25 header         : UNEXPECTED")
if header_late != header_early:
    print("header late d0..d3 :", [hx(x) for x in header_late],
          "(post-INIT state differs from the early read)")

early, late = vf(0x2F), vf(0x8F)
print("SSMD counts 2f/8f  :", early, late, "->",
      "PUBLISHED" if (early or late) else "EMPTY")
if early == 1 and vf(0x151) == 0x0001000C and not late:
    print("  note: the early count is the W30 pre-seeded descriptor, not a"
          " PMU-published table (late count absent/0)")
print("built args 140..14b:", [hx(x) for x in args])
print("args stock-identical:", args == STOCK)
print("control 130        :", hx(vf(0x130)), "(expect 0x0100ffd0)")
print("HWCFG 12c          :", hx(vf(0x12C)))
print("bytes 12d          :", hx(vf(0x12D)))
print("offset 12e         :", hx(vf(0x12E)))
print("boundary 12f       :", hx(vf(0x12F)))
print("port status 133    :", hx(vf(0x133)))

desc = vf(0x150)
print("unit0c offset 150 :", hx(desc), "->",
      "absent" if desc is None else ("not found" if desc == 0 else "found"))
print("unit0c desc 151..154:", [hx(vf(0x151 + i)) for i in range(4)])
perf2 = notes.get(0x564F031E)
print("PERF 2 (564f031e)  :", hx(perf2), "->",
      "OK" if perf2 == 0 else
      ("SKIPPED 0x56 (runtime retries)" if perf2 == 0x80000056 else "missing/rejected"))
c19 = notes.get(0x564F0440)
print("class-0x19 (0440)  :", hx(c19), "->",
      "OK" if c19 == 0 else
      ("INIT 0x40 tolerated" if c19 == 0x80000040 else "missing/rejected"))
stages = sorted((k, v) for k, v in notes.items() if 0x564F0400 <= k <= 0x564F04FF)
if stages:
    bad = [(f"{k:08x}", f"{v:08x}") for k, v in stages
           if v != 0 and k != 0x564F04F0]
    print("interleaved/runtime:", "all 0" if not bad else f"nonzero {bad}")
alarm = [line.strip() for line in text.splitlines()
         if "414300ff" in line or "Xid" in line or "AER" in line]
print("alarm              :", alarm[-3:] if alarm else "none")
