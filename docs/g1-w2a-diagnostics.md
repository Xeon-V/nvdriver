# W-2a halt-to-cause diagnostics (G1)

Consult this table before assuming an implementation bug when W-2a halts. W-2a
= power-only + VOLT group posts with the SET gate 0 (`V100_PMU_SEED=0`,
`PMU_POWER=1`, `VOLT_GROUPS=1`, `VOLT_INIT=1`, `VOLT_UNSAFE=0`).

| Halt signature (PMU PC or host status) | First suspect | Check |
|---|---|---|
| Halt at ACK write, host status `0x1f` (NV_ERR_INVALID_ARGUMENT) | ACK sent before parse complete, or wrong tail value | The ACK is `write32(MSGQ_TAIL, 1)` after a successful parse (`receive_init` prologue). Verify the write carries `tail + 1`, not a stale value. |
| Halt at `install_queues`, host status `0x56` (NV_ERR_NOT_SUPPORTED) | FB queue addresses outside the PMU's accepted range | Compare HPQ/LPQ/MSGQ offsets against the FB transport's fixed geometry (`0x200`/`0x8200`/`0x10200`; 16×`0x800`, 16×`0x800`, 16×`0x40`). The PMU rejects a queue index that does not match the expected order. |
| Halt at `set_falcon_value`, host status `0x56` | Falcon value wrong for the FB route (DMEM value used instead of the FB value) | Verify `os_debug_entry_point` is copied from the FB message (`0x24/+0x25`, captured `0x1d74`), not from a DMEM constant. |
| Halt at the first power group post | `notify_clients` fired before `ready = true`, or queue owners not published | Grep `ready = true`: exactly one hit, in the Services `update_falcon_value` (inside `accept`). Check `install_queues` returned Ok before `notify_clients`. |
| Halt at pool validation | Pool smaller than the command-memory geometry | Run gate 1: the captured FB message pool is `0x0800` at offset `0` (64 blocks). The pool is the command-memory region, **not** the sum of queue offsets; do not compare it to `0x200+0x8200+0x10200`. |
| Halt at the VOLT group post (W-2a only) | Gate scope wrong (I6) or the OBJVOLT object gate (`CMDSTEP 0x2d`) | Confirm the gate suppresses only the SET RPC (`init_apply_set`). If the group post is suppressed, W-2a is not "power-only". If `CMDSTEP 0x2d` appears, the OBJVOLT object gate blocked the groups — that is a separate prerequisite, not a G1 bug. |
| `dead0007` on unload after W-2a | ACR state not cleared on unload | Independent of G1; verify the unload path clears the same ACR tokens the stock trace clears. Do not fix it in G1. |
| PMU timeout (`0x65`) at the first post | Transport budget/interrupt entry | The INIT pass budget is `STEP_INIT`; `accept` adds only two metadata reads. Check the IRQ entry flag and `dead0007` state. |

## W-2b (the first VOLT SET) — failure branches

Run only after W-2a passes with the groups accepted (`load=0`, note `0114=2`);
same command with `VOLT_UNSAFE=1`, owner present. Full runbook:
`HANDOVER-20261207.md` §Path to the finish line.

| Symptom | Meaning | Next step |
|---|---|---|
| PMU halt at the SET (PC `0x25d86`, EXCI `0x11`) | the VOLT handler's object state is still missing/wrong | the five OBJVOLT constructors + `+0x152` graph (REA in `objvolt-init-port.md`); the PC names the table |
| SET status `0xd6` (`0x80|0x56`, refused) | the handler rejects the RPC class/type | compare `pmu_volt::init_volt_set_voltage_rpc` with the captured VOLT posts (n=245/246, func 5/2, len 236); check the client/rail index |
| SET timeout `0x65` | the PMU is not servicing the LPQ | check CPUCTL/queue state; the transport may be poisoned |
| duty/rail change but `raised=0` | the GET/step path returned an unexpected boot rail | inspect the `GV100 PMU VOLT` line's `get`/`uv` values |
| `dead0007` | teardown after a halt | cold power off; reset-ladder track |

Do not flip the `volt_unsafe_init_post` default until W-2b is clean.
