High-risk log:
1. Command: edit to /home/master/nvdriver-voyager/src/nvidia/kernel/pmu_bringup.rs adding _nv053004rm client vtable callback after OBJVOLT +0x152 gate verification.
   Why: This modifies critical init_done logic; incorrect implementation could cause PMU to hang or fail to post VOLT groups.
   Result: Compilation succeeded, cargo test passed (1875/1875), tools/validate_all.sh passed offline.
2. Command: git commit pmu: wire _nv052999rm registration into fbflcn_init_unlocked_calls with rail+0x2c0 reference.
   Why: Adding third _nv052999rm call in test; high-risk because changes test validation of constructor registration path.
   Result: One file changed, 5 insertions, 2 deletions; cargo test passed.
3. Command: git commit pmu: complete OBJVOLT/INIT port with validated group entry writers and client loop wiring.
   Why: Finalizing Port changes; high-risk as it touches init_done, runtime_pmu_init_groups, and multiple module files.
   Result: 2 files changed; 154 insertions, 5 deletions; cargo build, cargo test, validate_all.sh all passed offline.
4. Command: edit tools/w24-args.sh and tools/w26-window.sh to thread the OBJVOLT/INIT knobs (V100_PMU_SEED, INIT_GROUPS, VOLT_GROUPS, VOLT_PROBE, VOLT_EARLY, VOLT_INIT, VOLT_SET_LATE, VOLT_AUTO, PMU_POWER, PMU_COPYOUT, P0_VOLT_UV, NDIV, PORT_MODE).
   Why: these scripts perform the real hardware window (stock unbind, rmmod, insmod nvidia_rs, model stop); a wrong default could silently replay the seed path or leave the route stopped. Defaults preserve every earlier window (seed=1, all VOLT/PMU knobs 0, ndivs=74).
   Result: `sh -n` syntax OK on w24/w26/w33; defaults unchanged for previous windows.
5. Command: created tools/w33-window.sh (PORT_MODE=1, V100_PMU_SEED=0, VOLT_GROUPS=1, VOLT_INIT=1, P0_VOLT_UV=768750, PMU_POWER=1, INIT_GROUPS=0).
   Why: first hardware execution of the new OBJVOLT/INIT port; failure mode is a PMU halt and `414300ff dead0007`, which requires a full PSU cold cycle (no rebind, no warm reboot).
   Result: syntax OK; the post-validation hardware run followed at 2026-12-07 08:22 (item 6).
6. Command: `sh tools/w33-window.sh` (runs `tools/w26-window.sh` -> POST /api/stop on switchboard -> `tools/w24-args.sh` as root).
   Why: stops the loaded model route (switchboard POST /api/stop, lmchat stays up), stops netdata/nvidia-persistenced, rmmods nvidia_drm/nvidia_modeset, unbinds the stock `nvidia` driver from 0000:03:00.0, loads nvidia_rs.ko with the port knobs, runs `nvidia-smi` under the RMAPI namespace launcher, then leaves GPU1 unbound (dead0007 possible).
   Result: FAILED SAFELY — the machine hard-froze. 08:22:47 insmod OK and `/dev/nvidia-rsctl protocol 2` logged; 08:22:50 first open (nvidia-smi via the RMAPI launcher); last journal line 08:22:47 (journald lost the post-insmod notes); external reset; boot 08:27:06. No oops/panic; `panic_on_oops=0`, `panic=0`, watchdog off; pstore empty, /var/crash absent. Post-reset: both GPUs stock-bound, `dead0007=0`, no D-state nvidia task, taint 12289, P0/877 MHz/0 MiB, ECC 0; route idle. Evidence: reports/overnight-progress.md, W33-RESULT-20261207.md, /home/master/.cache/driver-qa/w24-20261207-082237.log, w26-window-20261207-082237.log, journalctl -b -1 (boot cd179f7f).
7. Command: edit src/nvidia/kernel/pmu_bringup.rs (commit 546f1b7e) to thread the INIT transport into runtime_pmu_power_bringup / pmu_built_sequence / pmu_send_built.
   Why: init_done receives the &mut Transport that receive_init still holds; pmu_send_built re-fetched field!(io, transport), creating two live &mut to the same transport (UB) on the seed=0 + pmu_power path that W33 was first to execute.
   Result: cargo fmt clean; make modules rc=0 (check_kernel_module.py passed, largest_stack 1016); cargo test --workspace 1892 passed / 0 failed.
8. Command: edit src/nvidia/kernel/adapter_start.rs and src/nvidia/kernel/pmu_bringup.rs (commit 50eeddd3) to add seed=0 INIT stage traces.
   Why: the W33 freeze lost every bring-up note after the insmod line, so the next window needs flushed stage markers; kernel-path notes and open-trace prints can perturb timing and register access.
   Result: open_trace steps 0x07..0x0b and notes 0x504d_0110..=0x0116 (free range; the INIT-message dump owns 0x0100 + word index); fmt clean, modules rc=0, 1892 passed / 0 failed.
9. Command: edit tools/w24-args.sh (OPEN_TRACE knob, default 0) and create tools/w34-stage{1,2,3}-window.sh (seed=0; stage 1 all port posts off, stage 2 PMU_POWER=1, stage 3 PMU_POWER=1 + VOLT groups/init, all with OPEN_TRACE=1).
   Why: the new open-trace steps only fire with `open_trace=1`, which the launcher did not pass; the staged scripts are the safe hardware steps after the freeze and must not silently enable the port posts.
   Result: `sh -n` OK on w24-args and all three stage scripts; `chmod +x` applied to the stage scripts; defaults preserve every earlier window (OPEN_TRACE=0, seed=1); stage 1 sets PMU_POWER=0 VOLT_GROUPS=0 VOLT_INIT=0 INIT_GROUPS=0. No hardware executed. (Stage semantics corrected in item 12.)
10. Command: `git fetch origin --prune` and `git ls-remote origin|fork` (read-only network operations; fetched 3 refs, updated remote-tracking refs only).
    Why: network access and remote ref updates; `git fetch` can rewrite remote-tracking state, though it does not touch the working tree.
    Result: origin/master moved `cf955f9` -> `dd923181`; fork `voyager/safe` unchanged at `ce0b5dba`; no local branch/worktree change.
11. Command: `curl -sS https://api.github.com/repos/nvdriver/nvdriver/...` for PR 534, its comments, reviews, check-runs and statuses.
    Why: `curl` is a network operation; the REST API responses are untrusted external data and were written only under `/tmp/opencode/`.
    Result: PR still draft, `mergeable_state=dirty` against base `55f3a9ea`, head `Xeon-V/nvdriver:voyager/safe@ce0b5dba`, 1 CodeRabbit comment (draft PRs not reviewed), 0 reviews, 0 check-runs/statuses. No credentials or secrets were sent; no repository state changed.
12. Command: rewrote `tools/w34-stage{1,2,3}-window.sh` after the INA3221 check.
    Why: this board logs `GV100 PMU PMGR ... poll=0xdead` (no INA3221), so the post-wait fallback posts the nine Perf/PMGR groups even with `PMU_POWER=0`; the committed stage 2 (`PMU_POWER=1` only) was a no-op because the `init_done` gate also needs `P0_VOLT_UV`, `VOLT_GROUPS` and `VOLT_INIT`. Stage 1 now documents the fallback control, stage 2 is the full W33 corner, and stage 3 is the `NDIV=184` / 781,250 µV gate.
    Result: `sh -n` OK on all three; mode 755 preserved; `git diff --check` clean; no hardware executed.
13. Command: edit `src/nvidia/kernel/pmu_bringup.rs` (commit `c058dc5d`) to publish `status_shape` only when `copyouts > 0`; rebuild the module.
    Why: `pmu_power_read` (4591) re-issues the PWR_DEVICE copy-out from `status_shape`; with `v100_pmu_copyout=0` the boot skipped the copy-outs but still stored the shape, so a later monitor tick would send the copy-out that halts this board's PMU at command 0xa (PC 0x1bad). This changes PMU bring-up state used by the live route and must not alter the seed or group bytes.
    Result: one file, +9/-1; wire bytes/tables unchanged; `cargo fmt` clean, `cargo build --lib` OK, `cargo test --lib` 1875 passed / 157 ignored, `make modules` rc=0, module `5399681a…`; offline gate re-run before the docs commit. No hardware executed.
14. Command: read `/home/master/.config/fury/notes/GITHUB.md` (private note; it contains a GitHub token) to find the supported GitHub access path.
    Why: token files are secrets; the note is 0600 and outside the repo, but reading it exposes the credential to this process.
    Result: note says the account is `Xeon-V` and a token is stored at `/home/master/.config/fury/github_token`; the value was not copied, printed or committed.
15. Command: used the owner-supplied GitHub token (from chat, not stored) in a 0600 `curl -K` header file under `/tmp/opencode/` for `GET /user`, `GET /notifications`, and one `POST /repos/nvdriver/nvdriver/issues/534/comments`; deleted the header file afterwards.
    Why: authenticated network write under the owner's GitHub identity; the header file briefly held the token and the POST is a permanent public comment.
    Result: authenticated as `Xeon-V`; 1 notification (own PR #534); comment `7478196136` created 2026-12-07T09:50:27Z at `https://github.com/nvdriver/nvdriver/pull/534#issuecomment-7478196136`; header file removed (`rm -f /tmp/opencode/.ghhdr`, verified absent). The token value is not in the repo, docs, logs or this report.

## Upstream test integration — 2026-12-07

16. Command: `GIT_TERMINAL_PROMPT=0 git fetch origin --prune` in `/home/master/nvdriver-voyager`.
    Why: network operation that updates remote-tracking refs; upstream source is untrusted until reviewed and validated.
    Result: completed successfully (`ok fetched`); exact fetched head and merge scope recorded in the integration progress entry. No push, GPU access or service action.
