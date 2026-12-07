# Replay/parity audit — 2026-12-07 (Phase 0.1–0.3)

Read-only analysis of the live stock capture against the driver's own tables,
plus two offline fixes found by it. No hardware was run.

## Inputs

| input | identity |
|---|---|
| stock VFIO trace | `reports/vfio-region-0000_03_00_0-stock.trace` (77,013,007 bytes; stock 580.178.04 on GPU1 `03:00.0` in a VFIO guest, 2026-12-05) → 290 posts, 294 MSGQ messages |
| decoded posts | `analysis/closed-driver-580/stock-posts-20261205.json` |
| seed | `/lib/firmware/nvidia-rs/pmu-seed/0000-03-00.0.bin` (41,576 bytes, sha256 `81960481659ac846…`, checksum valid) |
| post-INIT stock surface | `/home/master/analysis/vbios/stock-super-surface-gpu1.bin` (2,128,384 = `0x207a00` bytes) — **the group oracle** |
| fresh-INIT capture | `fresh-init-gpu1.bin` sha256 `c0afa2da…` — **not a group oracle**: 9.0 % byte equality with post-INIT, no group header (`01 ff 13 00` absent). The earlier claim that its headers match post-INIT is wrong for this file |
| VBIOS for the seed=0 builders | `live-v100-pcie-prom-512k.bin` (same result with the 256 KiB dump) |
| module | `make modules` OK (module gate PASS); `cargo test -p nv-rs-core --lib` 2013 passed, 158 ignored |

## 0.1a Seed replay (`stock::START`) vs the live capture

34/34 steps pair by unit/function/class with the captured stream.
**34/34 are byte-perfect after the `GROUPS[14]` fix** (33/34 before it).

- The one defect: `GROUPS[14]` (THERM class `0x23`) declared request `0x164`;
  the captured post `n=25` has heap `0x58` → request `0x44`. Fixed to `0x44`
  (`gv100_pmu_stock.rs`), heap test updated (`0x178` → `0x58`).
- Interleaved posts `n=9,10,12,13,14,15` are byte-identical to the embedded
  `RawRequest`s; `n=11` (HPQ unit `06` function 1) is the command the origin
  itself refuses (`0x56`), intentionally omitted; `n=38` is `PERF_CLASS19`,
  posted by its own path.

## 0.1b Seed surfaces vs the post-INIT stock capture

33 seed regions: **32 byte-identical**, including all three VOLT surfaces:

| surface | len | header in capture | seed |
|---|---|---|---|
| `0x1e4b50` (class 0x13) | `0x44` | `01 ff 13 00 01 00 00 00 01 00 00 00` | MATCH |
| `0x1e5770` (class 0x12) | `0x6a` | `01 ff 12 00 …` | MATCH |
| `0x1e5360` (class 0x14) | `0x22` | `01 ff 14 00 …` | MATCH |

One region differs: CLK class 2 @ `0x7f3f0`, 29/4020 bytes at a periodic
stride (`+0x3f, +0x8f, +0x93, +0x97`, repeating) — calibration/timestamp-like
values, layout unchanged. This group is posted after VOLT, not a VOLT
prerequisite.

The client blobs (`client-43a60.bin`, `client-3ba60.bin`) do **not** match the
post-INIT surface at `0x43a60/0x3ba60` (the capture holds a small header and
zeros there). Their provenance is the trace's write stream, not the
super-surface; they cannot be validated this way.

## 0.1c Seed=0 path (`gv100_pmu_tables`) vs the post-INIT stock capture

With the 512 KiB PROM, 8/9 groups build (`0x28` refused by design: the board's
P[10] has four derived devices, #136).

| group | bytes differ / region | note |
|---|---|---|
| PERF `0x1c` | 0 / 33808 | byte-identical |
| PERF `0x1b` | 0 / 69424 | byte-identical |
| PERF `0x19` | 0 / 122448 | byte-identical |
| PERF `0x1a` | 0 / 295184 | byte-identical |
| PMGR `0x2a` | **21 / 528** | built count/mask 7 / `0x7f`; stock 15 / `0x402f`; entries shifted (`0x50–0x7c` vs `0xf0–0xfc`) |
| PMGR `0x26` | 0 / 1552 | byte-identical |
| PMGR `0x27` | **7 / 32288** | `0x41c`, `0xbfc–0xc15` (shifted entry bytes, e.g. `0x98`) |
| PMGR `0x28` | refused | #136 derived-device refusal |
| PMGR `0x29` | **148 / 18112** | mask `0x801b` vs stock `0x819f`; missing policy values incl. 100 W (`0x186a0`) and 250 W (`0x3d090`) at `0x468+` |

The PMU accepted groups 1–7 in the 2026-12-03 windows (status 0), so these
diffs are not proven fatal — but the seed=0 path is **not stock-faithful in
three PMGR groups**, and `0x27` (sensor) is inside the posted 1–7 set.

## 0.1d Root cause of the stage-2 zero-group state (fix)

`pmu_built_sequence` gated the entire nine-group SET sequence on
`pwr_device_status_shape`, which returns `None` on this board (`derived > 1`).
The phase-1/2 dmesg proves the consequence: `stage=2 a=0xffff b=0` and
`stage=7 a=0` — **no group is posted at all**, so the VOLT SETs run without the
VFE/PMGR prerequisite the PMU's VOLT handler dereferences (the W7 halt at
`0x560`/`0x25d86`, EXCI `0x11`, then `dead0007` and the freeze).

Fix: post the SET groups regardless of the shape and use the shape only for
the copy-outs (`shape.is_some()` required for `copyouts`). With `limit=9` the
sequence now posts 1–7 and stops at the refused `0x28` (stage 3); with
`v100_pmu_groups=7` it posts 1–7 and returns cleanly. This restores the
2026-12-03 window state (1–7 accepted) instead of the zero-group state that
froze.

## 0.2 INIT message and queue geometry

- First FB MSGQ message: unit `0x0f`, class `0x00000f00`, length `0x38`,
  number 0 — the INIT notification. The stock reads element `+0x14..0x28`;
  the queue-length dwords at the REA offsets are zero, so this message does
  not carry the queue geometry.
- The stock's DMEM port traffic shows the DMAP allocator at `0x1b20`
  (`"DMAP"`): allocations **q0 `0x1b60` / `0x40`**, **q1 `0x1ba0` / `0x100`**,
  **pool `0x1ca0` / `0x2600`**. This independently confirms the cumulative
  geometry (`q1 = q0 + size0`, `pool = q1 + size1`) with live numbers from
  this GPU.
- Consequence for the port: `pmu_post_init::Boot` on GV100 must publish these
  queue owners (and the falcon descriptor/sw-managed area) before any client
  post; log the decoded geometry in the next window.

## 0.3 Post-stream annotation (290 posts)

INIT phase `n=0..41`: 12 group SETs (PERF 1–4, PMGR 5–9, VOLT 13/12/14), the
interleaved block (`0x0c` client SET/fn1, HPQ `0x06` fn1/fn20, unit `0x04`,
PERFMON `0x11`, PMGR fn4), VOLT LOAD/rail GET, THERM fn6/fn3 + groups 25/22/23/24
+ fn0a/fn4, CLK groups 1–6 + controller fn0a, PERF fn2 / class-19 load / fn0d
limits / fn0e read, CLK fn00 VF status.

Runtime tail `n=42..289`: `0x0c` fn2 ×199 (VF status poll), CLK fn0a/fn0b
(controller off/on, inject), VOLT fn5/fn2 (rail sanity/set), PERF fn0a/fn02,
THERM fn02/03/04/0a, ACR `0x0a`, PERFMON `0x11`, misc `0x03/0x08/0x0f`.

## Findings

| # | finding | status |
|---|---|---|
| F1 | `pwr_device_status_shape` gated the whole group SET sequence → zero prerequisites before VOLT (stage-2 `0xffff`) | **fixed offline** |
| F2 | `GROUPS[14]` (THERM `0x23`) request `0x164` vs captured `0x44` | **fixed offline** |
| F3 | PMGR `0x2a`/`0x27`/`0x29` builders differ from stock on this card | open (recorded) |
| F4 | client blobs not verifiable against the post-INIT surface | open (provenance = trace) |
| F5 | CLK class-2 seed region has 29 volatile bytes | open (not pre-VOLT) |
| F6 | GV100 `pmu_post_init::Boot` wiring + DMAP queue geometry | open (next code step) |

Next window (when the owner cold-boots): verify F1 on silicon — expect the
nine Perf/PMGR SETs to post (1–7 accepted, stop at the refused `0x28`) and the
known VOLT halt to remain. `VOLT_UNSAFE` stays off.
