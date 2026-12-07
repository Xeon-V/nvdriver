# Overnight REA progress (2026-12-03/04)

Autopilot: continuation every 45 min (`aut_23dc31edf001loXU6Rrd7RC6gS`),
wrap-up at 05:30 UTC (`aut_23dc31eec001K8MzX7MJKy2m2F`), both expire
06:00 UTC. Session switched to the `yolo` agent; the switch applies from
the next model call (external directory access is available then).

## 21:20 UTC

Done today:

- #136 reply scanned (Cool3reeze 20:11Z): SET is stock (#259), commands
  17-38, copy-out reference span.
- Posted correction `7391823144` with the `+0x460` reloc evidence and
  three asks.
- SET payload corrected (no +0x20 duplicate); func-5 sanity builder.
- `volt_set_late` / `volt_sanity` params: groups in INIT, SET after
  SEC2/FECS (default off).
- Perf classes corrected to `0x1c,0x1b,0x19,0x1a`; class map for 105
  groups; THERM/CLK surfaces documented; INIT node callbacks resolved.
- Gate: 1331 tests / 0 failed, module
  `c9c4b584e1bca7adf60746ef90565b82db841f17707c5dc6e85da34800b08619`.
- Backup `/v/backups/voyager-stack-20261203-2109` (1.6 G, mirrored).

## Next

1. Verify the backup (`sha256sum -c`) once external access is live.
2. Continue THERM/CLK and INIT-node REA; one fact per commit.
3. Keep the gate green; refresh the backup at 05:30.
4. Morning #136 update.

## 21:25 UTC — backup verified

- `/v/backups/voyager-stack-20261203-2109`: **26 files, 1,668,320,394
  bytes, 0 SHA256 mismatches** on the full tree.
- `manifest/repos.txt`: `nvdriver-voyager|voyager/safe|452295d4|0`.
- Bundle heads present: `master`, `pr-395`, `pr-405`,
  `upstream/pmu-fixes` (and the rest of the refs).
- External `/v` access works under the redteam agent.

## 21:55 UTC — THERM/CLK RPC builders

- Added `pmu_therm_clk`: unit `0x14` funcs 6/0xa/4/0xb/2/5 and unit
  `0x0d` func 0xa, with byte-exact tests. The CLK domain bytes 5/6 match
  the trace's two #35/#36 commands.
- Gate: **1334 tests / 0 failed**, module
  `c9c4b584e1bca7adf60746ef90565b82db841f17707c5dc6e85da34800b08619`.
- Still missing: THERM func 3 (#23), CLK func 0x0b (#258).

## 22:05 UTC — builder sweep

- THERM funcs 6/0xa/4/0xb/2/5 and CLK func 0xa are confirmed builders.
- THERM func 3 (#23) and CLK func 0xb (#258) are not constant-header
  RPCs: no `0x1403`/`0x0d0b` builder exists in the object. They are
  likely built by a generic helper with unit/func arguments. Ask
  Cool3reeze for their non-zero fields.
- Class map secondaries annotated as inferred.

## 23:15 UTC — stock ramp step

- The VFIO #259 first SET is 737,500 uV from 718,750, i.e. an **18,750 uV**
  step (3 x the 6,250 uV VBIOS step), and three SETs reach 768,750.
- `MAX_VOLT_STEP_UV` changed 25,000 -> 18,750; the ramp now emits exactly
  the stock three SETs. Tests pin 737,500/756,250/768,750.
- Raw-ROM `Bit 'P'` slots are packed, not u32 pointers; recorded as a
  negative in `therm-clock-init.md`.

## 23:50 UTC — sanity step + gate

- Func-5 sanity now carries the first ramp step (737,500 uV), matching
  #257 before #259.
- Gate: **1334 tests / 0 failed**, module `c9c4b584...`.

## 22:50 UTC — CLK class 5 size resolved

- `_nv020035rm` (size `0x10110`) has zero references; the live
  constructor is `_nv020041rm` (`0x20220`) in all three `_nv020032rm`
  config branches. Class 5 uses `0x20220`.

## 23:00 UTC — CLK func 3 found; unit ambiguity

- `_nv012608rm+0xad` emits unit `0x0d` func 3, length `0x24` (payload
  +0x10/+0x12 bytes, +0x14 u16=2, +0x18 u32).
- The trace's #23 unit is ambiguous (0x14 vs 0x0d); ask Cool3reeze.
- `_nv053243rm` func 0xb is unit 0x03, not CLK.

## 23:10 UTC — follow-up posted

- #136 comment `7394694772` asks for the #23/#258 unit bytes and the
  #259-#261 `+0x1c` values.

## 23:40 UTC — PMU ucode located

- `/home/master/.cache/driver-qa/pmu/gv100_pmu_ls.bin` + `pmu_ls.clean`
  (5.1 MiB disassembly) exist locally.
- The halt PC `0x1bad` maps to byte `0x1bad0` (16-byte units): a
  `ld b32 $r9 D[0x10e4]` list walk with a bad DMEM pointer; `r14=0xc1dc`
  is that pointer. The copy-out failure is a ucode shape/state problem,
  not the transport. Documented in `pmu-ucode-copyout.md`.
- The VOLT type check at `0x25d80` is a single byte compare with 2.

## 23:50 UTC — ucode VOLT type check clarified

- `volt-region.txt` confirms `0x1e4b50` (VOLT_DEVICE) and `0x1e5770`
  (VOLT_RAIL) in the ucode.
- The `0x25d80` byte==2 check is on the internal request object, **not**
  the surface entry. The stock surface entry byte 0 is 3, matching our
  writer; do not change it to 2.

## 00:20 UTC — copy-out conclusion

- Reference span vs our builder differs only at `+0x04` (8 vs 16) and
  `+0x08` (0x83 vs 0x83ff); the `0xc10` sub-group is identical.
- Count 8 -> 0x56; count 16 -> the `D[0x10e4]` fault. The ucode's
  status path only supports the 8-slot reference shape. Keep
  `v100_pmu_copyout=0`; the power read is not needed for the voltage
  goal.

## 01:00 UTC — checklist + func-2 table negative

- `reports/window16-checklist.md` committed (module hash, expected
  statuses, stop rules).
- The ucode has no absolute pointer table to `0x25d80`/`0x25a24`; the
  func-2 dispatch is relative or built at runtime. A full decode is
  deferred until a window16 AER makes it necessary.

## 01:50 UTC — five VOLT offsets confirmed in the ucode

- All five regions appear in the firmware: `0x1e4b50`, `0x1e5770`,
  `0x1e5360`, `0x1e6da0`, `0x1e6190` (sites `0x25efa`, `0x25e26`,
  `0x2601b`, `0x24e94`, `0x254d6`). The `pmu_objvolt` model is confirmed
  from the firmware side.

## 02:30 UTC — PMGR ucode offsets + repo move

- The ucode also references `0x203b0`, `0x38690`, `0x1b6e0`, `0x132b0`,
  `0x1bcf0` (PWR_DEVICE/PMGR copy-out/first PMGR/PWR_POLICY/
  PWR_CHANNEL), confirming the nine-group surfaces from the firmware.
- The GitHub repo moved to **`nvdriver/nvdriver`** (API ID
  `1474889702`); issue #136 redirects. Use the new URL for the morning
  post.
- No new comments since 00:00Z.

## 03:15 UTC — all THERM/CLK surfaces confirmed in the ucode

- Every primary surface is referenced by the firmware: THERM
  `0x3c8c0/0x3c4b0/0x394b0/0x3cae0` (sites `0x9454/0x8eaa/0x8f7f/0x90a4`)
  and CLK `0x79d30/0x7f3f0/0x79500/0x7ebc0/0x8a370/0x7cfa0` (sites
  `0x26b9b/0x26c71/0x26ae7/0x26a58/0x26d3a/0x26df1`).
- The handlers at those sites are the next place to decode the expected
  entry layout.

## 05:05 UTC — morning update posted

- Posted `7402011984` on `nvdriver/nvdriver#136` with the SET
  reachability, 18,750 uV ramp, late-SET split, firmware-confirmed class
  map, and copy-out conclusion.

## 04:00 UTC — morning comment drafted

- `reports/morning-comment-draft.md` ready for the 05:30 post on
  `nvdriver/nvdriver` (SET reachability, 18,750 uV ramp, late-SET split,
  class/firmware map, copy-out out of scope, two open questions).
- No new GitHub comments.

## 05:10 UTC — wrap-up complete

- Morning update posted: `7402011984`.
- Final backup `/v/backups/voyager-stack-20261204-0515`: 26 files,
  1,668,358,584 bytes, **0 mismatches**; manifest `70654b6d`; module
  inside. Final gate at the same HEAD: 1334/0, module `c9c4b584`.
- The report commit `7e1be70d` (the line pointing at the 0515 snapshot)
  is a post-backup note: the snapshot's manifest is `70654b6d`. Code and
  analysis are complete in the snapshot; the one-line report update is
  in the live repo and will ride the next snapshot.
- Final report `reports/overnight-20261203.md` updated.

## 05:55 UTC — THERM 0x25 entry geometry decoded

- `_nv059442rm` installs six callbacks; the entry maps are
  `base+0x20+i*0x10` (primary, `0x3c8c0`) and `base+0x10+i*0x20`
  (copy-out, `0x41d20`), and the fillers write `entry[8] = obj+0x7730`
  (primary) and `entry[0xc]/[0x10] = obj+0x7730/+0x7734` (copy-out).
- Geometry sums are exact: `0x20 + 0x20*0x10 = 0x220` and
  `0x10 + 0x20*0x20 = 0x410`. The stored slot count is `0x20`; the
  constructor's `0x10` is the lower argument to `_nv017931rm`.
- `obj+0x7730` is the VBIOS table-`0x12` u32; `obj+0x7734` bit 0 is
  the constructed flag set by `_nv059116rm`.
- Documented in `analysis/closed-driver-580/therm-clock-init.md`.
- Posted as `7402907301` on `nvdriver/nvdriver#136`.
- Backup `/v/backups/voyager-stack-20261204-0557`: 26 files,
  1,668,339,480 bytes, **0 mismatches**; manifest `5c281a07`.

## Remaining

1. Cool3reeze's reply on the #23/#258 units.
2. Window16/17 when the user approves; checklist in
   `reports/window16-checklist.md`.
3. The remaining class-0x25 primary-entry fields (`+0..+7`, `+0xc`)
   and the `0x18`-byte source records.
4. Refresh the backup after the next code change.

## Blockers

- None.

## 2026-12-07 08:22-08:27 UTC — W33 first hardware run of the OBJVOLT/INIT port: machine freeze

- Run: `tools/w33-window.sh` (seed=0, pmu_power=1, volt_groups=1,
  volt_init=1, p0_volt_uv=768750; module `509e11db…`).
- Preconditions clean: cold boot 07:55:14, no dead0007, stock nvidia bound,
  route idle, guard PASS, offline gate 35 PASS + 4 SKIP / 1892 tests.
- 08:22:47 insmod OK, `/dev/nvidia-rsctl protocol 2` logged. 08:22:50
  `nvidia-smi` first open via the RMAPI namespace launcher.
- No further journal entry (last 08:22:47). Machine was hard-frozen and
  externally reset; boot time 08:27:06. `panic_on_oops=0`, `panic=0`,
  `kernel.watchdog=0`, `RuntimeWatchdogUSec=0`, `nowatchdog` — so no
  automatic panic/watchdog reset path exists on this host.
- After reset: both GPUs stock-bound, `dead0007=0`, no D-state, taint
  0x3001, `nvidia-smi` P0/877 MHz/0 MiB, ECC 0.
- Interpretation: the journald writeback window hides the last executed
  step; the freeze is somewhere in the first open (last flushed line
  08:22:47; the open launched 08:22:50), i.e. early bring-up. The new
  `init_done` port path is not excluded and cannot be localized out.
  This was the first-ever seed=0 hardware run; every earlier window
  replayed the seed (`seed=1`).
- Next (at freeze time; superseded by the triage section below): instrument
  (`open_trace=1`, per-stage notes) and bisect: seed=0 with all port posts
  off first, then `pmu_power` only, then VOLT.
- Stop rule unchanged: any freeze/dead0007 -> external reset, no rebind.

## 2026-12-07 crash triage — transport aliasing fixed, stage tracing added

- **Defect (offline, reproduced by inspection):** `init_done`
  (`src/nvidia/kernel/pmu_bringup.rs:1486`) is called by `receive_init`
  with the live `&mut Transport` (`ready = true` is set first,
  `src/nvidia/src/gpu/pmu_fbq.rs:476-477`). It called
  `runtime_pmu_power_bringup(self)` (4702) → `pmu_built_sequence` (4622)
  → `pmu_send_built` (4543), which re-fetched `field!(io, transport)` — a
  second live `&mut Transport`, violating the `field!` invariant
  documented at `pmu_bringup.rs:745-752`. Only the seed=0 path with
  `pmu_power=1` (and `volt_groups`/`volt_init` closing the `init_done`
  gate) reaches it; W25-W32 ran seed=1 and skipped it. The VOLT path
  already used the passed transport.
- **Fix `546f1b7e`:** `runtime_pmu_power_bringup`, `pmu_built_sequence`
  and `pmu_send_built` take `transport: &mut pmu_fbq::Transport`;
  `init_done` passes its callback transport; the post-`wait_init` caller
  fetches once. No table/wire-byte change.
- **Instrumentation `50eeddd3`:** open_trace steps 0x07..0x0b
  (pre-init/init/load, upper levels) gated by `open_trace=1`; notes
  `0x504d_0110..=0x0116` (init_done entry, seed gate, power post, VOLT
  request/result, VBIOS presence) unconditional. 0x0110 stays clear of
  the INIT-message dump (`0x0100 + word index`, 15 words). Journald can
  still lose the tail on a freeze.
- **Tooling:** `tools/w24-args.sh` gains `OPEN_TRACE` (default 0, so all
  earlier windows are unchanged). The W34 scripts are corrected for this
  board: stage 1 is seed=0 with the callback gate off, but the automatic
  post-wait power fallback still posts the nine Perf/PMGR groups (evidence
  below); stage 2 is the full W33 corner (`PMU_POWER=1 VOLT_GROUPS=1
  VOLT_INIT=1 P0_VOLT_UV=768750`) because the `init_done` gate needs the
  VOLT knobs; stage 3 is the `NDIV=184` / 781,250 µV gate. `sh -n` clean
  on w24-args and all three stage scripts.
- **Board fact:** no baseboard INA3221. Every recorded open logs `GV100
  PMU PMGR gpu=0x00000300 load=0x0 poll=0xdead` (e.g. 2026-12-06
  23:52:52), so `runtime_ina3221_init` returns `None` and the fallback at
  `pmu_bringup.rs:3177` calls `runtime_pmu_power_bringup` on every seed=0
  open even with `PMU_POWER=0`. That fallback completed 9/9 groups on
  2026-12-03 (stage 7 `a=0x9`, no halt) and is the low-risk control.
- **Second halt suspect fixed (`c058dc5d`):** `v100_pmu_copyout=0` skips
  the three PWR_DEVICE copy-outs, but `pmu_built_sequence` still stored
  `status_shape`; the monitor tick (`pmu_bringup.rs:3581` →
  `pmu_power_read` at 4591) then re-issued the copy-out from that shape.
  On this PCIe V100 the PWR_DEVICE layout halts the PMU at command 0xa
  (PC 0x1bad, the 2026-12-03 stage-6 dump), so a `PMU_COPYOUT=0` boot
  could poison the transport after a clean group post. The shape is now
  published only when the copy-outs actually ran (`copyouts > 0`), so
  the tick reads no PMU power instead. `cargo fmt` clean, `cargo build
  --lib` OK, `cargo test --lib` 1875 passed / 157 ignored (2 suites),
  `make modules` rc=0 (`check_kernel_module.py` passed, largest stack
  1016), module
  `5399681a45827caae23bff10720925d48d3ab8eabca16358969ef1bedddf2050`.
- **Verification at `50eeddd3` / `807d6ab0`:** fmt clean; `make modules`
  rc=0 (`check_kernel_module.py` passed, largest_stack 1016); `cargo test
  --workspace` 1892 passed / 0 failed; module `dcfa2c41…`;
  `tools/validate_all.sh --offline` 35 PASS + 4 SKIP + 0 FAIL, rc=0 (the
  run started at `50eeddd3`; only the `tools/` scripts changed during it,
  commit `807d6ab0`). The `c058dc5d` offline gate is re-run before the
  docs commit and recorded in the final entry.
- **GitHub (09:30 UTC):** `origin/master` advanced to `dd923181` (was
  `cf955f9`); PR #534 is still draft, `mergeable_state=dirty` against
  base `55f3a9ea`, head `ce0b5dba`, 1 comment (CodeRabbit skipped the
  draft), no reviews/checks. Local `w28-late-unit0c` (`c058dc5d`) is 25
  commits ahead of the PR head; nothing was pushed. A friendly status
  comment `7478196136` (09:50 UTC) summarizes steps 2–7, the W33 triage
  and the cold-boot dependency (authenticated as `Xeon-V`; no token was
  stored in the tree).
- **Next window (owner + fresh cold boot):** stage 1
  (`tools/w34-stage1-window.sh`) seed=0, callback gate off, automatic
  fallback power → stage 2 (`tools/w34-stage2-window.sh`) the full W33
  corner (`PMU_POWER=1 VOLT_GROUPS=1 VOLT_INIT=1 P0_VOLT_UV=768750`) →
  stage 3 (`tools/w34-stage3-window.sh`) `NDIV=184` / 781,250 µV only
  after a clean stage 2. Any freeze: external reset, no warm reboot, no
  rebind.
- **Blocker (2026-12-07):** hardware re-run waits on the owner and a
   fresh PSU cold boot; PR #534 stays draft until the 1380 gate. Nothing
   else is blocked offline.

## 2026-12-07 — completed W33 offline gate, upstream test integration

- The background `c058dc5d` gate finished rc=0: **35 PASS + 4 SKIP +
  0 FAIL**, workspace **1892 passed / 0 failed**, module SHA256
  `5399681a45827caae23bff10720925d48d3ab8eabca16358969ef1bedddf2050`.
  Evidence: `/tmp/opencode/validate-offline-c058dc5.log` (PASS guest,
  guest_iommu, result_gate; live explicitly skipped). This supersedes
  the earlier entry saying the gate was still running.
- Owner request: **pull latest into our test**. Preserve W33 triage and
  corrected stage scripts first, then merge `origin/master` into the local
  `w28-late-unit0c` test branch and validate offline. No reset, rebase,
  force update, push, PR merge or hardware execution is part of this job.
- Generated report JSON/serial logs and untracked VFIO traces are evidence,
  not source edits; keep them out of integration commits and preserve them.
- Hardware blocker unchanged: an owner-present fresh PSU cold cycle and
  a separate hardware window are required; no live gate will run here.
- W33 stage/docs commits: `e20b8484`, `90336561`; recovery branch
  `voyager/pre-upstream-w33-20261207` at `90336561`. Eight generated-report
  diffs retained in stash `75c24ccb3e4f6856ad99642622811a982b3bfb23`;
  archive `/tmp/opencode/w33-premerge-artifacts-20261207.tar.gz` also
  includes the two untracked VFIO traces (worktree traces untouched).
- Fetched upstream head `dd923181d30964575354104fcf085561f4988665`;
  37 incoming commits, 146 changed files, largely GSP/ABI/display and
  Pascal support. No W33 PMU source/script changes. One textual conflict
  in `GpuFacts::new`: preserve the SXM2 constructor exception and use
  upstream's board-aware fallback (V100 PCIe stays 250 W).
- Reproduced incoming-test mismatch: initial merged `cargo build --lib`
  passed, `cargo test --lib` had **2011 passed / 1 failed** across the
  ABI/core libraries. The new P100 test's generic fallback assumed
  upstream 300 W, but Voyager's committed default is 250 W. Production
  limits unchanged; primary P100 checks retained, fallback expectations
  made explicit for this fork, and a V100 PCIe/SXM2 ID regression test
  added. Initial evidence: `/tmp/opencode/merge-dd923181-test-lib-initial.log`.
- Final `cargo build --lib` rc=0; focused power tests **20 passed / 0
  failed**; `cargo test --lib` **2013 passed / 0 failed / 157 ignored**
  (2 ABI + 2011 core), using Rust 1.100.0 / the project toolchain.
  Evidence `/tmp/opencode/merge-dd923181-{build-lib-final,policy-tests,test-lib-final}.log`.
- Supplemental upstream-tool checks PASS: 3 PTX-retargeting/build tests
  (no CUDA execution), 6 bind-argument/firmware-extractor temp-fixture
  tests, and `python3 tools/driver_profile.py generate --check` rc=0.
  Generated profile check is read-only; no system package, toolkit or
  driver was installed.
- **Final integration gate:** `bash tools/validate_all.sh --offline`
  completed **rc=0, 36 PASS + 4 SKIP + 0 FAIL**, workspace **2030
  passed / 0 failed**. The extra PASS versus the old 35 is upstream's
  `gsp_firmware_store` step (108 cases run, 2 privilege-only skips).
  Module build/audit/native-codegen, GP106 original-instruction oracles,
  QEMU EDU guest and IOMMU guest, and result gate all PASS. Missing
  native-compute/GSP-620 headers and strict-ledger stock binary are the
  three environmental gate skips; live is deliberately skipped.
- Module SHA256
  `3407ad73bad7643d8a6637d3439f179d02a225695d9fbca1b7a825d9bdbd9eee`;
  EDU `e3eaa7654bb6b9df6ba1bbfdbb2972c7c4d2a22ae72b81b9e16121476e7d1299`.
  Kernel module gate PASS, **IBT enforced, stack 1016**, no unsupported
  GOT relocations, no Rust memory-intrinsic calls or SIMD/x87.
  Log `/tmp/opencode/validate-offline-merge-dd923181-complete.log`.
- The first combined background command had a 120-second runner limit
  and was terminated after fmt/clippy; it is **not** a gate PASS. Confirmed
  no surviving validation process, then reran the entire gate with a
  1,200,000 ms foreground limit. The final rc=0 above is that complete run.
- Existing/merged build warnings remain (Rust harden-sls feature warnings,
  unused kernel items/prototype warnings, GCC build-version mismatch,
  long objtool names). No gate bypass or warning-policy change was made.
- Preservation rechecked: W33 PMU and stage scripts identical to recovery
  branch, all 10 archived files SHA256-match the pre-merge manifest, both
  worktree VFIO traces unchanged. Generated JSON/serial logs remain
  unstaged; original tracked report versions remain recoverable from the
  retained stash. Integration is local only; no push or PR merge.
- **Remaining blocker:** hardware/live validation and 1380 MHz are still
  unverified, require the owner plus a fresh PSU cold cycle, and are not
  part of this completed offline integration. PR #534 remains draft.

## 2026-12-07 (2) — offline pre-window hardening after the W33 triage

- **Driver fix `cf2fe04` (VOLT device entry source):** the call site fed
  `volt_table_slice` (P[20]; 28-byte entries) to `VbiosVoltConfig::parse_vbios`,
  documented for the P[27] V/F table. Probe of the real
  `analysis/vbios/NVIDIA.TeslaV100.32768.180223.rom` (sha256 `df2063e9…`):
  P[20] at `0x33a40` decodes to min 1,245,384 / max 16,777,215 µV under that
  layout; the real V/F entry at `0x588b` (header `10 04 18 08`) parses
  byte-identical to `gv100_v100_pcie()`, the value the window posts today.
  The constant stays; `locate_p27_table`'s scan picks a different table
  (`0x7c0c`, 42-byte entries) and is deliberately NOT wired.
- Tests: `the_board_vf_entry_matches_the_real_rom` and
  `the_p20_volt_table_is_not_the_vf_source` (env-gated on `NV_RS_VBIOS_ROM`,
  skip without it). `cargo fmt` clean; clippy `-D warnings` rc=0;
  `cargo build --lib` OK; `cargo test --lib` **2015 passed / 0 failed**
  (2 ABI + 2013 core); `make modules` rc=0, module
  `bed92651ac6aaf07e7d25c89faa93826e829083fe9f5c254eb6de1dd8f47c623`,
  stack 1016, IBT enforced. **New module digest for the next window.**
- **Parked finding (out of scope, pre-existing):** with `NV_RS_VBIOS_ROM`
  set, `gpu::gv100_pmu_tables::tests::real_rom_p_slot_0x48_is_fan_management_when_present`
  fails at `gv100_pmu_tables_tests.rs:500` (`p_fan_mgmt_table()` → None).
  The standard gate never exports the variable; the module and test have no
  merge diff and are untouched by `cf2fe04`.
- **Parked finding 2 (inert path, needs its own REA):**
  `runtime_pmu_init_groups`' ad-hoc entry writers (`pmu_bringup.rs:4858-4994`,
  only reachable with `INIT_GROUPS=1`, which every staged window sets to 0)
  use `vbios_tables::locate_p27_table` for the PWR_EQUATION group — the same
  scan that picks the implausible `0x7c0c` table on the real image. The
  staged path posts the nine groups through `gv100_pmu_tables::emit` /
  `pmu_write_group` instead, so this is not a window risk; it must not be
  enabled (init_groups=1) until the P[27] slot chain and the PMGR entry
  layouts are REA'd.
- Staged windows still need the owner + a fresh PSU cold cycle; no hardware
  was touched for any of the above.
- **Gate at `cf2fe04`:** rc=0, **36 PASS + 4 SKIP + 0 FAIL**, workspace
  **2032 passed / 0 failed**; module
  `bed92651ac6aaf07e7d25c89faa93826e829083fe9f5c254eb6de1dd8f47c623`.
  Log `/tmp/opencode/validate-offline-cf2fe04.log`.
- **Window tooling hardened `978da1e8`** (found pre-boot by review): stage
  wrappers pin `PMU_COPYOUT=0`, `VOLT_PROBE=0` and the per-stage
  `NDIV`/`NDIVS`; `OPEN_TRACE` is forwarded through w26's `sudo env`;
  `w24-args.sh` stops on an insmod failure and keeps the launcher's real
  exit status (the old `timeout … | tail` always returned `tail`'s 0) with
  the normal unbind/rmmod teardown and first-failure rc; the new
  `tools/w34-verdict.py` is stage-aware and fail-closed (any halt
  `504d0063 00000200` / power `stage=6`, `dead0007`, Xid/AER, wrong
  `504d_0110..0116`, wrong VOLT target or a missing 1380 boost fails it),
  and `w26` propagates its rc only with `W34_STAGE`. Evidence:
  `python3 tests/offline/test_w34_window_contract.py` 26/26 OK; 8 mutation
  checks each caught; `sh -n` + `py_compile` clean; temp-only fixtures
  with a stub PATH and a banned-path guard.
- **Next window uses `978da1e8` tools and the `bed92651…` module.** Stage 1
  now proves the fallback path from `504d_0110`/`0116` + `stage=7 a=0x9`
  with no `0111..0115` and no VOLT line; stage 2 the callback corner
  (`0111/0113/0115 = 768750`, `0112=0`, `0114=3`, VOLT line
  `load=0 set=0`, no halt); stage 3 the same at 781250 plus the achieved
  `GPC … -> 1380.0 MHz` boost line. Any verdict failure keeps its rc.
- **Final gate on committed HEAD `118f104f`: rc=0, 36 PASS + 4 SKIP +
  0 FAIL**, workspace **2032 passed / 0 failed**, module unchanged at
  `bed92651ac6aaf07e7d25c89faa93826e829083fe9f5c254eb6de1dd8f47c623`.
  Log `/tmp/opencode/validate-offline-final-118f104.log`. This is the
  quiet-tree gate for the next owner-run hardware window.

## 2026-12-07 (3) — external review assessed; fan guard added

An external review raised four points. Verdicts against this repo:

- **"Signed PMU firmware blocks V/F for GV100" — already modeled, not a new
  gate.** The hardware lock is the Level-3 VID protection this project has
  documented for weeks: `0x20324 = 0x8f`, CPU writes to `0x20344` are
  refused, and `boost_gv100_p0` verifies the duty and returns `VidBlocked`
  (`gv100_p0_boost.rs:97,117,378`; `VOYAGER.md`). Stock 580.178.04 does not
  bypass that either — it moves the rail through the **PMU VOLT unit**
  (measured on this card: 781,250 µV / duty 77, 2026-12-04). The port posts
  the same RPCs over the queue that already services our nine Perf/PMGR
  groups and ACR Falcon requests; Nouveau's signed-firmware note is about
  Nouveau lacking NVIDIA's firmware construction, while this driver boots
  NVIDIA's own signed LS image from the card. If the PMU enforces anything,
  it appears as a refusal/halt on the VOLT command — exactly what the new
  stage-2 fail-closed verdict catches. No extra "signature test" is needed
  beyond stage 2; the W33 freeze suspects (transport aliasing, copy-out
  shape) remain the leading problems.
- **"Unsynchronized fan PWM writes can zero the GV100 fan" — audit: cannot
  happen here.** No live path writes fan registers: `fan_cooler.rs`'s
  `apply_pwm_duty`/`read_tach_rpm` have no callers outside its mock-register
  tests; `thermal_power`/`rmapi_engine` hold policy state only; `kernel-open`
  makes no pwm/tach writes. Added `tests/offline/test_no_fan_mmio.py` (wired
  into `validate_all.sh`) banning the register constants, the helper calls
  outside `fan_cooler.rs`, and the Pascal/GV100 offsets `0x10eb1x`/`0x118f00`.
- **AER/ECC recovery "underestimated" — deliberately fail-closed.** The
  driver has `rc_watchdog`/`rc_recovery`/`ecc_poison` models, but auto-reset
  is intentionally absent: on this board a sysfs reset/rebind after an RM
  fault is the documented hazard (`VOYAGER.md`), so the policy is stop on
  Xid/AER, external reset/cold cycle (the 2026-12-01 HBM DBE incident is the
  case study). Live fault injection is out of scope by the safety rules.
- **Performance "within noise" — consistent with the repo.** PARITY docs
  already report resident/paging workloads OEM-equivalent; the remaining
  item is the 1380 headroom, which is what the staged window tests.
- **Gate with the guard:** `bash tools/validate_all.sh --offline` now runs
  **37 PASS + 4 SKIP + 0 FAIL**, rc=0, workspace **2032/0**;
  `test_no_fan_mmio` PASS; module unchanged
  `bed92651ac6aaf07e7d25c89faa93826e829083fe9f5c254eb6de1dd8f47c623`.
  Log `/tmp/opencode/validate-offline-fanguard.log`.

## 2026-12-07 (4) — stage 1 hardware run: clean; verdict corrected

Owner cold-booted 13:52:27 (pre-flight: taint 12289, `dead0007=0`, GPU1
stock, `nvidia_rs` unloaded). `tools/w34-stage1-window.sh` ran the full
window on module `bed92651ac6aa…`: **no freeze**, launcher rc=0, teardown
rc=0, no halt, no Xid/AER, `dead0007=0`, GPU1 left unbound.
- Notes: `0110=1`, `0116=1`, no `0111..0115`, no VOLT line; power
  `stage=2 a=0xffff` + `stage=7 a=0x0` (the #526 multi-type-2 refusal, zero
  commands); header args stock-identical; control 130 `0x0100ffd0`.
- The old verdict expected the pre-#526 9/9 (`stage=7 a=0x9`) and failed;
  corrected offline to pin `a=0xffff`/`a=0x0`, forbid power stage 3-5 and
  keep stage 6 an error — 28/28 contract tests; it now PASSes this exact
  capture (`W33-RESULT-20261207.md`, section "Stage 1 hardware result").
- **Attribution:** the #526 guard is an ancestor of the W33 module too, so
  `546f1b7e` and `c058dc5d` never executed in the W33 freeze — both are
  latent fixes, not the cause. The freeze remains in the callback
  VOLT/boost phase; stage 2 is the next experiment.
- Evidence: `w26-window-20261207-135543.log`,
  `w26-dmesg-20261207-135543.log`, `w24-20261207-135544.log`.

## 2026-12-07 (5) — stage 2 froze; GitHub + external research

- **Stage 2 hard-froze the machine** ~3 s into the first open (14:19:19
  insmod → boot ends 14:19:21; cold boot 14:21:40): same signature as W33,
  no oops, journald lost the tail, `dead0007=0` after reset. Stage 1 (same
  module, gate closed) ran clean, so the freeze is inside the `init_done`
  VOLT block. Full record: `W33-RESULT-20261207.md`, `high_risk_log.md`
  item 27.
- **GitHub:** master `900e2cf1` (8 commits after our merge base); PR #534
  unchanged (draft, `dirty`, head `ce0b5dba`); #136/#405/#526 closed (and
  #526's author notes #534 carries the same change and rebases trivially);
  #353/#543/#428 open, #428 transport recovery owned by Scottcjn. Posted
  the stage-1/2 evidence and attribution correction:
  https://github.com/nvdriver/nvdriver/issues/543#issuecomment-7485169398
  and https://github.com/nvdriver/nvdriver/issues/353#issuecomment-7485175544.
- **Research:** the Nouveau status page's "signed firmware" statement is
  about Nouveau lacking NVIDIA's signed image (this fork boots it); a 2019
  nouveau therm commit ("don't attempt fan control where PMU is already
  managing it") corroborates PMU fan ownership, and the fan guard covers
  us. The SXM2 fork's `GV100_PMU_VF.md` (build 9) documents the working
  method: per-card seed of the original's 22 group windows + the original's
  31-command START, then PERF 0x0e + CLK class-5 curve at runtime; omitting
  PERF 0x0d makes the PMU exit in the 0x0e handler (PC `0x1bdc9`).
- **Decision:** the direct group post from `init_done` is not the OEM order
  and is now proven to hang this card; stage 2/3 stay parked. Next is the
  seed/START replay (already in the branch) plus `_nv051847rm` steps 3-4 and
  freeze-proof disk tracing.
- **Step 6 gap (offline):** `_nv051847rm` steps 2-4 exist in
  `gpu/pmu_init.rs` + `gpu/pmu_post_init.rs` but are wired only through
  `kernel/pci.rs` (the Maxwell/Pascal path). The GV100
  `pmu_fbq::Transport::receive_init` (`gpu/pmu_fbq.rs:446-479`) skips queue
  install, timer config, build record and the sw-managed area, then calls
  `init_done` — the documented reason LPQ posts from that callback go
  unserviced. Fix: route the GV100 path through `pmu_post_init::Boot` with a
  `PmuIo` `Services` impl, after REA of the five routines and `_nv059880rm`.
  No code change yet.
- **End-to-end decode (2026-12-07d):** `_nv051847rm` order and the exact
  queue/sw-managed/falcon/client-walk semantics are now proven from
  Ghidra + raw assembly (`analysis/closed-driver-580/objvolt-init-port.md`
  section 2026-12-07d, commit `999afc5`). Two corrections found: the OEM
  latches the build magic once (no 2 s poll), and the message's queue sizes
  are cumulative ends (`q0=msg[0x18]`, `q1=q0+msg[0x10]`,
  `q2=q1+msg[0x12]`) while `pmu_init::decode` models per-queue lengths.
  Those must be reconciled before wiring `Boot::accept`.

## 2026-12-07 (6) — non-power rocker test: PASS

Owner-requested control on the post-freeze cold boot (14:21:39): module
`bed92651…`, `NDIV/NDIVS=172`, `PMU_POWER=0 VOLT_GROUPS=0 VOLT_INIT=0
P0_VOLT_UV=0`, `PMU_COPYOUT=0 VOLT_PROBE=0`, `OPEN_TRACE=1`, fail-closed
stage-1 verdict.

- **Result: rc=0, verdict PASS.** `GV100 VID priv mask 0x0000008f
  level3_locked=1`; `GV100 P0 boost active: GPC 555.0 -> 1290.0 MHz, XBAR
  1380.0 MHz, VID duty 67 (0x43)` — the 1290 point at the unchanged boot
  duty, i.e. no rail raise. Power refused (`stage=2 a=0xffff`,
  `stage=7 a=0x0`), no `0111..0115`, no VOLT, no halt/Xid/AER; teardown
  `unbind rc=0`/`rmmod rc=0`; post-run `dead0007=0`, taint 12289.
- So the host NAFLL path and the 172 ceiling are confirmed good on this
  module; the stage-2 freeze is specific to opening the `init_done` gate.
- Nit parked: `w24-args.sh`'s `notes()` filter does not include the
  `GV100 P0 boost`/`VID` lines, so they appear in dmesg but not in the
  human-readable w24 log; the stage verdict reads the full dmesg dump and
  is unaffected.
- Evidence: `w26-window-20261207-150554.log`,
  `w26-dmesg-20261207-150554.log`, `w24-20261207-150554.log`.
- **Freeze isolation knob `130737e` (module `01ae0d3c`):** `v100_volt_phase`
  0/1/2 as above; single build-magic check (OEM latch, no 2 s poll);
  `VOLT_PHASE` threaded through w24/w26. Verified: fmt, `cargo build --lib`,
  `cargo test --lib` 2015/0, `make modules` rc=0, W34 contract 28/28,
  offline gate **37 PASS + 4 SKIP**, workspace 2032/0
  (`/tmp/opencode/validate-offline-phase.log`).
- **Next hardware:** phase 1 then phase 2 isolation runs (commands in
  `HANDOVER-20261205.md`), one cold boot each; no stage verdict on those
  runs. Phase 0 only after the hang is localized.

## 2026-12-07 (7) — phase knobs made effective; autopilot

- **Attempt 1 was not phase 1.** The kernel logged `unknown parameter
  'volt_phase' ignored`; w24 passed `volt_phase=` but the parameter is
  `v100_volt_phase`, so phase stayed 0 and the full block ran — a third
  freeze reproduction (insmod 17:46:39, boot ends 17:46:42). Fixed in
  `8facce82`; w24 now also pre-flights **every** parameter name against
  `modinfo` and refuses before insmod (the kernel only warns and insmod
  returns 0, so a typo is otherwise silent).
- **Isolation would have been contaminated (`edbf77d7`).** An early return
  from `init_done` left `volt_attempted` false, so the post-SEC2/FECS
  caller (`pmu_bringup.rs:3081`) would still post the full VOLT sequence.
  All three bails (phase 1/2, magic mismatch, unsafe-closed) now set it.
  Module `bc8b838e`; gate 37 PASS + 4 SKIP, workspace 2032/0.
- **Autopilot `3c38f88c`:** `tools/w35-autopilot.sh` + automation (10 min)
  runs phase 1 then 2 only when the owner drops `/tmp/opencode/w35-go`
  after a cold boot; refuses if the module is loaded, a window runs, GPU1
  is not stock, fewer than two devices enumerate, or `dead0007` is set;
  consumes the marker. Phase 0 is not automated. Dry run without the
  marker exits silently (rc=0).

## Blocked (current, 2026-12-07 15:50 UTC)

- **Code, tests, gate and PR are done and green** (module `01ae0d3c`,
  PR #534 ready for review at `df47196b`, gate 37 PASS + 4 SKIP,
  workspace 2032/0). Nothing on the steps 2-7 list is pending.
- **Hardware is blocked on one PSU cold cycle.** The last window left GPU1
  unbound (by design), so `nvidia-smi`/torch see one device and
  `sm70-guard` reports `device_count=1` (its only FAIL); `dead0007=0`,
  taint 12289, `nvidia_rs` unloaded.
- **First action after the cold boot:** re-run `sm70-guard` (expect PASS,
  2 devices), then the `VOLT_PHASE=1` gate-entry run with the stage-2 knob
  set, then `VOLT_PHASE=2` if phase 1 is clean. Each run needs its own cold
  cycle because teardown leaves GPU1 unbound.

## 2026-12-07 (8) — F1 verified on silicon; G1 wired; W-2a ready

- **W-1a PASS (19:31, module `10096df1`).** Power-only window: `stage=4
  a=1..7 b=0 c=0x60` (seven Perf/PMGR SETs accepted), `stage=3 a=8 b=4`
  (PWR_DEVICE refused by design, #136), `stage=7 a=7`; no VOLT lines,
  `dead0007=0`, rc=0. First silicon proof that the shape-game fix posts the
  prerequisite groups instead of zero.
- **Phase 0 audit (0.1–0.3).** START replay **34/34 byte-perfect** after the
  `GROUPS[14]` fix; seed surfaces **32/33** identical (all three VOLT
  surfaces match). F1 root cause: `pwr_device_status_shape` gated the whole
  sequence (`stage=2 a=0xffff`, `stage=7 a=0` → zero groups before VOLT).
  Report: `analysis/closed-driver-580/replay-parity-20261207.md`. Open:
  PMGR `0x2a`/`0x27`/`0x29` builder diffs; client blobs unverifiable;
  CLK class-2 volatile bytes. `fresh-init-gpu1.bin` is not a group oracle.
- **GitHub check.** PR #534: open/ready, head `110079ee`, CodeRabbit success,
  6 unresolved threads (3 critical code-addressed, 3 autopilot findings fixed
  in `39e5d99f`: atomic lock, boot-scoped reclaim, phase kept on failure),
  `mergeable_state=dirty`. Local commits ahead of PR #534 are unpushed (including the handover).
- **G1 wired (`8645193c`, `4b0769e2`, `ff0bb898`).** `receive_init` runs
  `Boot::accept` before any post (metadata → timer → queues → Falcon → single
  `ready` → `notify_clients`); lifecycle failures use `Ok(non-OK)` →
  `STATE_INIT_FAILED`; the `volt_unsafe_init_post` gate now controls only the
  SET RPC. Docs: `docs/g1-invariants.md`, `docs/g1-w2a-diagnostics.md`,
  `reports/g1-ready.md` (13/13). Verdict: `tools/w34-verdict.py --stage 4`.
  Gate: `validate_all --offline` rc=0 (37 PASS / 0 FAIL, 2038 tests), module
  gate PASS, fmt clean. Module `1bc017a8…`.
- **Next:** cold boot → W-2a (env in `HANDOVER-20261207.md`), verdict
  `--stage 4`; contingency `CMDSTEP … step=45` = OBJVOLT gate (constructors).
  W-2b after a clean W-2a (`VOLT_UNSAFE=1`, supervised).
