# G1 readiness gate (pre-W-2a)

One line per item; the hardware window opens only when all thirteen are green.

- [x] I1–I7 recorded in `docs/g1-invariants.md` (with the binding E1/E2/E3/E4/E5
      decisions and the W-2b prediction).
- [x] `Init` from the FB message unit test passes with the capture fixture:
      `init_from_fb_message_preserves_all_fields` — pool `0x800`@`0`, Falcon
      `0x1d74`, status 0, timer `None`, queues `0x200/0x8200/0x10200`
      (16×`0x800`, 16×`0x800`, 16×`0x40`).
- [x] Pool check passes: 64 command-memory blocks / `0x800` bytes at offset 0
      (the corrected I4; the "pool ≥ queue offsets" form is invalid).
- [x] Services unit tests pass: `services_install_queues_rejects_mismatched_geometry`
      (hard Err), `services_notify_calls_hook_once` (one `init_done`, after
      metadata, `ready` already true).
- [x] `receive_init` fail-closed tests pass: `receive_init_fail_closed_on_ack_failure`
      (Err, never ready) and `receive_init_fail_closed_on_metadata_failure`
      (`Ok(non-OK)`, `STATE_INIT_FAILED` channel, never ready). The queue
      failure is covered by the Services hard-Err test; the `receive_init`
      geometry is constant-validated.
- [x] `ready = true`: exactly one executable hit, in
      `PostInitIo::update_falcon_value` (inside `Boot::accept`)
      — `pmu_fbq.rs`.
- [x] `init_done(`: exactly one call site, in `PostInitIo::notify_clients`
      (inside `Boot::accept`) — `pmu_fbq.rs:1132`; the `pci.rs`/DMEM scaffolding
      is untouched.
- [x] Timer config recorded: `wired: None, reason:` the captured stream has no
      timer-install step and the VFE re-evaluation is host polling (I7).
- [x] `pci.rs` diff is empty (`0` lines) and `codegen_audit.rs` is untouched;
      `Boot::accept`/`Services` signatures unchanged.
- [x] Gate-scope test passes: `volt_gate_blocks_only_set_rpc`
      (`init_apply_set(late, gate)` — SET only; groups always post).
- [x] W-2a diagnostic table exists: `docs/g1-w2a-diagnostics.md` (every row has
      a check; the pool row uses the corrected geometry).
- [x] W-2b prediction recorded in `docs/g1-invariants.md`.
- [x] `cargo test -p nv-rs-core --lib`: 2019 passed, 158 ignored; `make
      modules` + the kernel module gate PASS; `tools/validate_all.sh --offline`
      **rc=0, 37 PASS, 0 FAIL, 2038 tests passed** (2026-12-07, after
      `cargo fmt`).
- [x] Addendum (E6): a real W-2a stage exists in `tools/w34-verdict.py`
      (`--stage 4`): it requires the seven `stage=4 a=1..7 b=0 c=0x60` SETs,
      `stage=3 a=8 b=4`, `stage=7 a=7`, no copy-outs, and the VOLT line with
      `set=0xffff`/`load=0x0`; verified with a synthetic pass capture and two
      negative captures (halt, missing groups).
