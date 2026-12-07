# G1 invariants (non-negotiable)

Every G1 code review and every test checks this list. Invariant violations
block the hardware window. G1 wires the OEM INIT lifecycle
(`pmu_post_init::Boot`) on the GV100 FB transport.

| ID | Invariant | Consequence of violation |
|---|---|---|
| I1 | `ready = true` is set only inside `Boot::accept`, after `install_queues` and the Falcon step, before `notify_clients`. The single write lives in the Services `update_falcon_value` step (`pmu_fbq.rs`, `PostInitIo`). | Post-init race: a concurrent post sees `ready` before the queues exist. |
| I2 | The INIT ACK is written immediately after a successful parse; an ACK write failure returns `Err` with `ready` never set. **Amendment (2026-12-07):** the ACK lives in `receive_init`'s prologue, not literally inside `Boot::accept`, because the firmware-status check (`firmware_status(message.status)`, OEM `_nv028473rm`) must run before the lifecycle and the `Boot`/`Services` signatures are symbol-pinned by `codegen_audit.rs` (I5). The order is parse → ACK → status → lifecycle, exactly the pre-G1 order. | PMU times out waiting for the ACK; or the ACK follows a message that failed to parse. |
| I3 | `Io::init_done` is called only from `Boot::accept` at the `notify_clients` step (`pmu_fbq.rs`, `PostInitIo::notify_clients`). The pre-G1 call site in `Transport::receive_init` is removed. The `pmu_irq_service.rs:143` `transport.receive_init` entry point stays. | Power groups and VOLT posts run before queues/Falcon are installed — the stage-2/W-2a failure. |
| I4 | **Corrected against the capture:** the FB INIT message pool is `0x0800` bytes at offset `0` (live trace element `0x18200`; silicone CMDMEM log: 64 blocks / largest_free 2048), Falcon `0x1d74`, status `0`. The queue geometry is the transport's fixed FB layout — HPQ `0x200` (16×`0x800`), LPQ `0x8200` (16×`0x800`), MSGQ `0x10200` (16×`0x40`) — and every window must fit the mapped surface. "Pool ≥ HPQ+LPQ+MSGQ sizes" does **not** apply: those numbers are offsets, and the pool is the command-memory region, not the DMEM sw-managed area (max `0x101f`, DMEM route, out of G1 scope). | The gate-1 test passes a message that is not the FB route, or the pool check is meaningless. |
| I5 | `pci.rs` is not modified except for deletions. G1 touches only `pmu_fbq.rs`, `pmu_post_init.rs`, `pmu_irq_service.rs` (and their tests). **`codegen_audit.rs` pins `pci.rs`'s function signatures** (`NV_RS_AUDIT_GV100_PMU_*`), so `Boot::accept` and the `Services` trait signatures must not change either. | The implementer wires the dead DMEM scaffolding, or breaks the symbol-pinned audit anchors. |
| I6 | `volt_unsafe_init_post` controls only the VOLT **SET RPC**. The groups and `VOLT_LOAD` always post with the gate 0; only the SET is suppressed (`pmu_post_init::init_apply_set`). W-2a runs with the gate 0 (groups validated, no SET); W-2b sets it to 1. Every gate bail keeps setting `volt_attempted` (the `edbf77d7` invariant) so the late post-SEC2/FECS path stays closed. | W-2a is mis-scoped: it either skips the group post (losing validation) or includes the SET (defeating the gate), or the late path re-posts. |
| I7 | The OEM timer config is recorded with either `wired: Some(...)` or `wired: None, reason: ...`. **Decision: `None`.** The captured stock stream has no timer-install step between the queue setup and the client walk (FB INIT message → DMEM DMAP/alloc reads → `0x00`/`0xffd0` boot-argument writes → posts n=0..41; no timer RPC), and the periodic VFE re-evaluation is host-driven polling (`0x0c` fn2 ×199). The DMEM-route timer payload is out of G1 scope. | A W-2b VFE halt has no diagnostic path. |

## Binding end-to-end decisions (audit 2026-12-07)

- **E1 error channel:** lifecycle failures surface as `Ok(non-OK status)` so
  `wait_init` lands in `STATE_INIT_FAILED`; `Err` maps to `STATE_STARTED` and is
  reserved for prologue IO failures (register/surface reads, the ACK write).
- **E4 notify stays fail-soft:** `PmuIo::init_done` swallows VOLT errors and
  returns Ok, so `accept` completes and the kernel reaches `STATE_INIT_DONE`
  even when VOLT fails (today's capped-GPU behavior). The OEM aborts its client
  walk on the first non-zero; ours deliberately does not. Do not change this
  in G1.
- **E3 freshness:** `Transport` (and the `Boot` created per `receive_init`) is
  fresh per adapter start; `shut_down` also resets `power_ready`/`post_timer`.
- **E2 fence:** no signature changes to `Boot`/`Services`; no `pci.rs`
  additions; `codegen_audit.rs` untouched.

## W-2b prediction

W-2b passes if and only if the existing VOLT post payloads (device, rail,
policy) are byte-correct for the V100 VBIOS. If W-2b halts at the VOLT group
post or the SET, the five OBJVOLT constructors (`_nv060704rm` → `_nv060977rm`)
are the next step, and the halt PC identifies which constructor (device, rail,
or policy) is missing. Do not assume the G1 wiring is wrong if W-2b halts at
VOLT; check the payload first.
