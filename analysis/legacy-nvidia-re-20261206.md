# Legacy NVIDIA driver opening / RE — source map for GV100 PMU V/F

Date: 2026-12-06. Read-only research; no hardware touched.

Purpose: collect the public and local work on opening up NVIDIA drivers —
Linux and Windows — and mark what is directly usable for the GV100 PMU V/F
path in this repo, what is only structural evidence, and what is a dead end.

## 0. Bottom line

- The Volta PMU firmware runs Heavy Secure (HS). The host cannot read or write
  its internals; the only supported-looking path is the PMU's command/RPC and
  boardobj interface. This is why we are replaying the stock RPC stream rather
  than patching PMU code.
- NVIDIA's own open-source Tegra driver (`nvgpu`) contains the closest public
  Volta-family implementation: GV11B is Volta, and the tree has the PERF/VFE,
  VOLT, and PMU super-surface interfaces. It is not a dGPU GV100 driver, but
  its structures and RPC IDs match the shape of our stock trace.
- The three details that matter for W29 are confirmed by `nvgpu`:
  - SSMD descriptor is `{id, offset, size, rsvd}`, 32 entries at offset 0;
    `id & 0xFFFF` is the member, `BIT(16)` = SET, `BIT(17)` = GET_STATUS.
  - `PERF` RPC IDs: `LOAD = 0x01`, `VFE_INVALIDATE = 0x0B`,
    `VFE_EQU_EVAL = 0x0A`.
  - The stock class-0x19 command is a PERF-unit boardobj load (unit 0x13,
    function 0, class 0x19); the open headers name `PERF_LOAD 0x01` and the
    VFE_VAR/EQU classes, but do not name class 0x19 itself, so its exact
    subtype remains unverified.
  - `VOLT` GV10x RPC IDs: `SET_VOLTAGE = 0x01`, `LOAD = 0x02`,
    `GET_VOLTAGE = 0x03`; the `VOLT_RAIL` group carries the VFE-equation
    indices that the VFE equations later reference.
- Windows/NVAPI gives a host-side V/F map (Pstates20, undocumented 128-point
  V/F curve) but on V100 NVML reports a core V/F offset range of 0..0, so it
  is instrumentation/oracle material, not a shortcut for voltage.
- The V100 VBIOS work (`scvxzf1/v100-vbios-research`) is the strongest
  independent V100 result: 1785 MHz at stock voltage on SXM2, with the VFE
  table decoded. It also shows the real ceiling is voltage/VID, not policy.
  Its flash attempt erased the chip; the safe route was a registry override.
- The working nvdriver V100 fork omits unit 0x0c (I2C/InfoROM), PERFMON 0x11,
  PMGR functions 4/2, and the callback form of PERF 0x0a. That is the same
  direction as our W29 skip/retry.

## 1. Official NVIDIA disclosures

### 1.1 `NVIDIA/open-gpu-doc`

URL: https://github.com/NVIDIA/open-gpu-doc
Rendered: https://nvidia.github.io/open-gpu-doc/

Relevant documents:

- `Falcon-Security/Falcon-Security.html` — NS / LS / HS modes. Quote:
  “In [HS] mode, the microprocessor is a black box — it’s not possible to read
  or write any Falcon internal state or Falcon registers from outside the
  Falcon … The only way to enable this mode is by loading microcode that has
  been signed by NVIDIA.” PMU is called the “kitchen sink” Falcon and keeps
  physical-memory access in NS.
  Applies because: our PMU is HS; no host-side PMU code patching. The
  RPC/boardobj stream is the only interface.
- `BIOS-Information-Table/` — BIT `P` performance table and pointers.
- `MemoryClockTable/`, `MemoryTweakTable/` — VBIOS memory clock/timing tables.
- `virtual-p-state-table/` — vP-state table, version 1 for GF11x..GM20x;
  Pascal+ changes structure. Useful as legacy V/F table semantics, not V100.
- `volta/gv100/` — only `index.html` + `kind_macros.h` (124 KB of SM kind
  macros). No PMU/VFE register documentation.
- `pascal/` — FBPA, MMU format, MSI interrupt docs. No V/F.
- `turing/host/`, `turing/tu102/` — Turing host/register docs, not Volta.

### 1.2 `NVIDIA/open-gpu-kernel-modules`

URL: https://github.com/NVIDIA/open-gpu-kernel-modules
README (620.85.02): “The NVIDIA open kernel modules can be used on any Turing
or later GPU” and “must be used with GSP firmware”.
Applies because: Volta has no GSP and is outside this source drop. The PMU/GSP
command and boardobj concepts carry over, but there is no GV100 PMU
implementation here.

### 1.3 Tegra `nvgpu` (GV11B, Volta family) — the closest open Volta code

Upstream: `git://nv-tegra.nvidia.com/linux-nvgpu.git`
Mirror: https://github.com/OE4T/linux-nvgpu
Local copies: `/home/master/analysis/nvgpu/`
Provenance: `commit.patch` is commit
`d3f96dfa96a8aafe6f5035e2ed24425141e4202e`
(“gpu: nvgpu: gv10x volt rail boardobj changes”, 2018-02-14, Mahantesh
Kumbar). The newer `super_surface.c` is from the rel-36 tree.

Key files and what they establish:

| Local file | Content | Why it matters here |
|---|---|---|
| `gpmuifperf.h:43-57` | `NV_PMU_RPC_ID_PERF_LOAD 0x01`, `..._VFE_EQU_EVAL 0x0A`, `..._VFE_INVALIDATE 0x0B`, `..._VFE_EQU_MONITOR_SET/GET 0x0C/0x0D` | The stock PERF commands are named. The class-0x19 load is the PERF LOAD family; VFE invalidate is the runtime retry we already send. |
| `gpmuifperf.h:62-66` | `struct nv_pmu_rpc_struct_perf_load { hdr; u32 scratch[1]; }` | A LOAD RPC is a header + one scratch word, which matches the stock 0x440 load shape better than a large payload. |
| `gpmuifperfvfe.h:33-57` | VFE var values, result union (`freq_m_hz`, `voltu_v`, `vf_gain`, `volt_deltau_v`), `nv_pmu_perf_rpc_vfe_load { bool b_load; }` | The class-5 curve is the output of VFE equations; `VFE_LOAD` is a boolean load, not a clock value. |
| `gpmuifperfvfe.h:163-204` | `nv_pmu_vfe_equ` (var idx, next, output type, ranges), compare/minmax/quadratic equations, E255 group | The VFE equation groups the PMU evaluates. The stock `PERF 0x0d` monitored-equation set is the same idea. |
| `gpmuifvolt.h:31-63` | `VOLT_RAIL`/`VOLT_DEVICE`/`VOLT_POLICY` boardobj classes; `nv_pmu_volt_volt_rail_boardobj_set` with `rel_limit_vfe_equ_idx`, `ov_limit_vfe_equ_idx`, `vmin_limit_vfe_equ_idx`, `volt_delta_uv[]` | SSMD member 0x0C is VOLT_RAIL (our W19b note); the 0x410-byte member-0x0C client group is therefore the VOLT_RAIL group. It references VFE equations by index, so it must be placed before the equations are evaluated. |
| `gpmuifvolt.h:257-267, 343-349` | Older `VOLT_RPC_ID_LOAD 0x00 / SET_VOLTAGE 0x02 / GET_VOLTAGE 0x03`; GV10x `VOLT_SET_VOLTAGE 0x01 / LOAD 0x02 / GET_VOLTAGE 0x03` | Our VOLT get uses the GV10x `GET_VOLTAGE 0x03` path; the stock's unit-0x0c stream is the older I2C/InfoROM unit, not this RPC. |
| `gpmuifvolt.h:355-390` | `nv_pmu_rpc_struct_volt_load`, `..._volt_set_voltage` (client id + rail list), `..._volt_rail_get_voltage` (rail idx + uV out) | Confirms the shape of the VOLT get/set requests and the rail-index model. |
| `perf_gv100.c:101-119` | `gv100_perf_pmu_vfe_load()` executes `PERF VFE_INVALIDATE`; a callback thread then runs `nvgpu_clk_set_fll_clk_gv10x`; VFE callback is `NV_PMU_PERF_MSG_ID_VFE_CALLBACK` | Confirms the order: invalidate, then clock/FLL set; the VFE callback triggers the re-evaluation. This is the runtime path we are trying to unblock. |
| `super_surface_priv.h:48-72` | 32 descriptors, 16 bytes each; `{id, offset, size, rsvd}`; `BIT(16)` SET, `BIT(17)` GET_STATUS | Our `w(0)==0x0001000C && w(8)==0x410` scan is exactly the SET descriptor for member 0x0C (VOLT_RAIL). `w(4)` is the offset. |
| `super_surface.c:105-153` | Reads `idx * 16` from the super surface, logs `id/offset/size/rsvd`, masks `id & 0xFFFF` | Independent confirmation that the descriptor table starts at offset 0 and the member ID is the low 16 bits. |
| `volt_pmu.c:123, 167, 278` | `VOLT LOAD`, `VOLT_RAIL_GET_VOLTAGE`, `VOLT_SET_VOLTAGE` RPC calls | Shows the intended PMU RPC flow for rail voltage; our `runtime_pmu_volt_query_logic_rail_raw` is the same query. |

Local checks:

- `client-43a60.bin` is 1040 = 0x410 bytes; it contains no literal
  `0x43a60`/`0x3ba60` little-endian address (checked), so uploading it at the
  descriptor offset does not leave a stale internal pointer.
- The 0x410 header begins `35 10 02 35 19 01 32 90 ...`, consistent with a
  boardobj group rather than a flat V/F table.

Consequence for W29: the late-unit0c descriptor scan is structurally correct,
and the class-0x19-at-INIT tolerance is the right shape. If the runtime PERF
LOAD still fails, decode it against `nv_pmu_perf_rpc` (`function`,
`b_supported`, `b_success`, `flcn_status`) rather than treating 0x40 as a
generic error.

## 2. Nouveau / envytools — the legacy Linux RE lineage

- PMU documentation: https://envytools.readthedocs.io/en/latest/nvrm/pmu/index.html
  and SEQ ISA: https://envytools.readthedocs.io/en/latest/nvrm/pmu/seq.html
  PMU is NVIDIA's PDAEMON firmware; SEQ is the scripting ISA used for DVFS on
  older GPUs. The docs describe opcodes, stack/scratch layout, and the host
  command queue.
- PDAEMON/Falcon: https://envytools.readthedocs.io/en/latest/hw/pm/index.html
  and https://envytools.readthedocs.io/en/latest/hw/falcon/isa.html
  Falcon ISA/IO registers, secure modes, xfer ports. The same Falcon model is
  under the Volta PMU, but on Volta the firmware is HS.
- REclock EVoC 2014:
  https://lists.freedesktop.org/archives/nouveau/2014-June/017577.html
  A funded proposal to reverse-engineer NVA3/5/8 voltage/frequency scaling.
  It names the exact pieces: PLL tree, VBIOS performance levels, PDAEMON/PMU,
  SEQ scripts, memory-training risk. This is the canonical “people tried to
  open NVIDIA V/F” document.
- `mupuf/pdaemon_trace`: https://git.832008.xyz/mupuf/pdaemon_trace
  Tools to trace the reclocking policy of PDAEMON/PMU on Kepler; includes a
  Nouveau patch, `pwr_read`, fake load generators.
- `envytools/nvbios` VDT/PWM voltage tables:
  https://github.com/envytools/envytools/blob/f102b823/nvbios/nvbios.c
  `VDT` opcode invokes the PMU to set NVVDD from a VDT entry; versions
  0x10/0x12/0x40/0x50 describe PWM/GPIO voltage ranges and step sizes.
  This is the legacy table format that the V100 VFE table replaced.
- Karol Herbst, XDC2016 “Power management update on Nouveau”:
  https://www.x.org/Events/XDC2016/Program/karol_nouveau_pm.pdf
  GPU Boost 1.0/2.0, VID/VMAP/CSTEP/PMode/BOOST/vPSTATE tables, and the
  warning “Pascal is completely different”. Useful for the table semantics,
  not for Volta PMU internals.

- `nvidia-settings` / NV-CONTROL: the open-source host-side control path.
  On V100 the NV-CONTROL clock-editable flag is 0 and the core offset range is
  0..0 (`v100-vbios-research/docs/99`), so it cannot move the V/F point; it is
  a read-back/dead-end path, not a shortcut.

What carries over: the RPC/boardobj model, the VFE equation concept, the
VBIOS V/F table lineage, and the memory-reclocking hazard. What does not:
the old SEQ scripts and PMU firmware reimplementation, because Volta PMU is
HS and not host-loadable.

## 3. Windows / NVAPI map

NVAPI is the stable user-mode surface; the kernel driver (`nvlddmkm.sys`) is
closed. The community has reverse-engineered the NVAPI function IDs and
struct layouts used by MSI Afterburner, NVIDIA Inspector, ASUS GPU Tweak III,
and LACT.

### 3.1 Documented NVAPI

- https://docs.nvidia.com/nvapi/group__gpupstate.html
  `NvAPI_GPU_GetPstates20` / `SetPstates20`, `NV_GPU_PERF_PSTATES20_INFO`,
  per-P-state clock entries and voltage deltas.
- https://docs.nvidia.com/nvapi/group__gpuclock.html
  `NvAPI_GPU_GetAllClockFrequencies`, public clock domains.

### 3.2 Open-source tools and RE notes

| Source | What it shows | V100 relevance |
|---|---|---|
| https://github.com/Demion/nvapioc | Open NVAPI overclock: `-core`, `-mem`, `-cvolt`, `-mvolt`, `-curve`, `ClockBoostLock` (index 6 voltage) | Shows the `SetPstates20` clock/voltage-delta calls; V100 Tesla may expose only a subset. |
| https://github.com/vuplea/simple-nvidia-undervolt | Minimal NVAPI interop; `GetPstates20`/`SetPstate0Offsets`; notes the read/write asymmetry of the memory offset | Good reference for the exact `Pstates20` struct/mask semantics. |
| https://github.com/ilya-zlobintsev/LACT/issues/936 | Loong0x00’s undocumented NVAPI V/F curve: `0x21537AD4` VfPointsGetStatus (128 points, struct 0x1C28, data at +0x48, 28-byte stride), `0x507B4B59` VfPointsGetInfo, `0x465F9BCF` ClientVoltRailsGetStatus (uV at +0x28), `0x23F1B133` VfPointsGetControl, `0x64B43A6A` ClkDomainsGetInfo | The best public map of the modern V/F curve ABI. Discovered by Ghidra RE of ASUS GPU Tweak III `Vender.dll`. The 128-point curve is confirmed on RTX 50xx; older cards may use a legacy path. |
| https://gist.github.com/Loong0x00/0163c73d9379d6e683d83c2718791048 | Read-only Linux PoC for the 128-point V/F curve via NVAPI | Shows the struct layout and the “read-only, no hardware changes” approach. |
| https://github.com/hekmon/aiup/blob/main/overclocking/nvvf/README.md | `nvvf` package: V/F points, clock-domain ranges; notes OC Scanner/Afterburner modify driver boost tables | Documents the “driver table, not stock hardware curve” caveat. |
| https://www.loong0x00.com/notes/blackwell-independent-clock-domains | Runtime RE of Blackwell GPC/XBAR/SYS/NVD curves and rail arbitration | Modern method: per-domain V/F curves, domain-wide offsets, rail requests. Not V100, but the measurement style is reusable. |
| https://docs.nvidia.com/nvapi/... (NVML) | `nvmlDeviceSetGpcClkVfOffset` / `GetGpcClkVfOffset` (driver 555+) | On V100, `GetGpcClkVfOffset=0`, min/max 0 (`v100-vbios-research/docs/99`), so not a voltage shortcut. |

Windows RE technique that transfers: load the vendor DLL / `nvapi64.dll` in
Ghidra, locate `nvapi_QueryInterface`, resolve the function ID passed in
`eax/rcx`, and map the caller’s struct writes. This is exactly how the
128-point curve IDs above were found. The kernel side (`nvlddmkm.sys`) is a
much larger target; the Linux `nv-kernel.o_binary` is the same RM code with
symbols/strings, so our existing REA is the cheaper path.

### 3.3 Legacy Windows VBIOS editors (lineage, not V100)

- NiBiTor 6.06: https://www.guru3d.com/download/nvidia-bios-editor-download-nibitor
  Pre-Maxwell BIOS editor: core/memory clocks, voltages, timings, fan.
- Kepler BIOS Tweaker / Maxwell BIOS Tweaker:
  https://www.overclock.net/threads/nvidia-maxwell-kepler-bios-editing-thread-gtx-2xx-to-9xx-now-supported.1467851
  and https://www.pizzaundervolt.com/maxwell-bios-editing-guide
  Voltage/frequency tables, power/TDP rows, boost table. Maxwell is commonly
  described as the last generation where VBIOS editing is practical without
  breaking signatures; V100 is far past that and uses PMU/VFE tables.
- nvflash is the flashing tool; on V100 `--check` reported “Restricted or
  unsupported” in the scvxzf1 work, and the physical flash attempt erased the
  chip. Treat `--check` refusal as a hard stop.

### 3.4 The Windows overclocking lineage (people/tools)

- RivaTuner / MSI Afterburner (Alexey “Unwinder” Nicolaychuk): the long-running
  Windows overclocking stack; V/F curve editor, OC Scanner, voltage control.
  Closed source, but its behaviour is the de-facto reference for NVAPI
  Pstates20/VF-point use.
- NVIDIA Inspector (Orbmu2k): NVAPI-based clock/voltage domains and shader
  clock; useful as a read-back oracle.
- GPU-Z (TechPowerUp): VBIOS dump and sensor read; the usual first step before
  any VBIOS work.
- nvflash (including community-modified builds): VBIOS read/flash. On V100
  `--check` reported “Restricted or unsupported”; do not flash.

## 4. V100-specific community work

### 4.1 `scvxzf1/v100-vbios-research`

URL: https://github.com/scvxzf1/v100-vbios-research
Local: `/home/master/analysis/v100-vbios-research/`

What it did (SXM2-16GB, VBIOS 88.00.4F.00.09):

- Overrode the VBIOS image through the proprietary driver’s own
  `/proc/driver/nvidia/registry` binary key `vbios`; payload is
  `rom[0x0A00:0x50A00]` (327,680 bytes). The override is read once per
  `nvidia.ko` lifetime, at adapter init; `rmmod` clears it.
- Changed 20 bytes in Image3 (NPDS data): power row4 300→350 W, XBAR/SYS
  1530→1912, GPC/app 1312→1800, ENTRY0_Q, checksum.
- Measured 1785 MHz sustained at stock voltage; 263 W peak; no throttle flags.
  Conclusion: the 1785 ceiling is voltage/VID, not policy. Raising the VFE
  slot-14 1912 clamp only changes reporting.
- Memory clock could not be changed (HBM2 PLL locked at POST); only the
  reported value moved. `nvidia-smi -lmc` unsupported.
- Physical flash: `nvflash --check` said “Restricted or unsupported”; the
  CH341A write erased the chip (readback all 0xFF). Recovered with a full 1 MiB
  backup. Lesson: do not flash; the registry override is reversible.

Local docs to cite:

- `README.md:11-24` — English summary and results.
- `docs/03-时钟墙实测.md:136-163` — VFE clamp/voltage-limit diagnosis.
- `docs/03-时钟墙实测.md` Appendix A — VFE table: header `30 07 19 0f`
  (ver 0x30, 25 rows, 15 cols), data at 0x3218F, 24-byte slots
  `[lo f32][hi f32][value f32][a f32][b f32][rsvd f32][tag]`; slot 14
  (0x322DF) is the f32 1912.0 clamp; slot 0 is a voltage transform
  (1025–1069 mV → 1140 mV).
- `docs/06-刷写尝试与教训.md:68-108` — nvflash restriction and the erased
  chip; `:112-138` — recovery procedure.

Caveat: SXM2-16GB, different VBIOS and power cap from our PCIe-32GB cards.
The VFE structure and the “voltage is the wall” conclusion are the reusable
parts; the offsets are not.

### 4.2 Working nvdriver V100 fork

`https://github.com/The-Geek-Freaks/nvdriver-v100-overclock`
Local: `/home/master/analysis/sxm2-fork/nvdriver-v100-overclock/`
Doc: `/home/master/analysis/the-geek-freaks-v100/docs/GV100_PMU_VF.md`

Working points:

- 31-command stock START, per-card seed, curve/VFE, rail band 4 grid steps.
- PERF 0x0d is mandatory: without it the PMU exits in the PERF 0x0e handler
  (PC 0x1bdc9) because the monitored equations were not defined.
- PERF 0x0a in callback form (request flags 3) is not reproduced; the change
  completes without it.
- Not reproduced: PMGR functions 4 and 2, PERFMON (unit 0x11), I2C/InfoROM
  (unit 0x0c), and the PERF 0x0a callback (`GV100_PMU_VF.md:126-147`).
- The groups come from the original driver’s memory, not the VBIOS; the seed
  is the byte oracle.

This is the same shape as W29: skip the unit-0x0c interleaved block at INIT,
keep PERF 0x0d, let the runtime VFE re-init do the load. The late-unit0c
re-post is an extra repair for our SSMD-assigned offset; if the descriptor is
absent, W29 proceeds without it.

### 4.3 Our own `v100-pll`

`/home/master/v100-pll/FINDINGS.md`

- FBR-RAM-Downloader register protocol: `PMC_BOOT_0` canary, 16 FBPAs,
  coeff `PLDIV[21:16] NDIV[15:8] MDIV[7:0]`; stock 0x14102 = 877.5 MHz.
- HBM ndiv 78 (1053 MHz) produced an uncorrectable HBM double-bit error on
  GPU0 (Xid 48/171), retired a page (Xid 63), and forced a reboot.
- Policy: no HBM overclock; `v100_pll` is blocked by modprobe; this is not a
  core-clock path.

## 5. What changes for W29/W30

1. **No code change required for the descriptor scan.** `nvgpu` confirms the
   SSMD is 32 × 16-byte entries at offset 0, `id & 0xFFFF` is the member,
   `BIT(16)` = SET. Our `w(0)==0x0001000C && w(8)==0x410` and `offset=w(4)` is
   the correct read.
2. **SSMD member 0x0C is VOLT_RAIL.** Treat the 0x410 member-0x0C blob as
   its boardobj group (the open header does not decode the blob
   byte-for-byte). It carries VFE-equation indices; the VFE equations must be
   loaded/evaluated after the rail group is in place. The late-unit0c upload
   at the descriptor offset is the right repair for our SSMD layout; the blob
   has no embedded literal address.
3. **The class-0x19 command is a PERF-unit boardobj load, exact subtype
   unverified.** If it still fails at runtime, inspect the RPC reply
   (`b_supported`, `b_success`, `flcn_status`) and compare the request with
   `struct nv_pmu_rpc_struct_perf_load` (header + one scratch word) and
   `NV_PMU_RPC_ID_PERF_LOAD 0x01`. The stock `PERF_CLASS19` payload carries
   class 0x19 at byte 16 and flag 0x01 at byte 17; the header is unit 0x13,
   function 0x00, byte 4 = 0x1b.
4. **Runtime order is validated.** `perf_gv100.c` runs `VFE_INVALIDATE` then
   the FLL/clock set, with a VFE callback. Our runtime start sends the
   invalidate first and then the 32-step re-post; that matches the open GV11B
   code.
5. **Windows is an oracle, not a shortcut.** On V100, the driver exposes zero
   core V/F offset range; the useful Windows material is the NVAPI function-ID
   map and the V/F curve struct layouts, which can be used if we ever want to
   read the driver’s own curve on a Windows install.
6. **Do not flash the VBIOS.** The scvxzf1 attempt erased the chip; the
   registry override is reversible. Our PMU path is the safer one, and the
   board policy forbids HBM overclock and the 250 W cap change.

## 6. Source list

Official:

- https://github.com/NVIDIA/open-gpu-doc
- https://nvidia.github.io/open-gpu-doc/Falcon-Security/Falcon-Security.html
- https://github.com/NVIDIA/open-gpu-kernel-modules
- https://github.com/OE4T/linux-nvgpu (mirror of `nv-tegra.nvidia.com/linux-nvgpu.git`)

Legacy Linux RE:

- https://envytools.readthedocs.io/en/latest/nvrm/pmu/index.html
- https://envytools.readthedocs.io/en/latest/nvrm/pmu/seq.html
- https://envytools.readthedocs.io/en/latest/hw/pm/index.html
- https://envytools.readthedocs.io/en/latest/hw/falcon/isa.html
- https://lists.freedesktop.org/archives/nouveau/2014-June/017577.html
- https://git.832008.xyz/mupuf/pdaemon_trace
- https://github.com/envytools/envytools/blob/f102b823/nvbios/nvbios.c
- https://www.x.org/Events/XDC2016/Program/karol_nouveau_pm.pdf

Windows/NVAPI:

- https://docs.nvidia.com/nvapi/group__gpupstate.html
- https://docs.nvidia.com/nvapi/group__gpuclock.html
- https://github.com/Demion/nvapioc
- https://github.com/vuplea/simple-nvidia-undervolt
- https://github.com/ilya-zlobintsev/LACT/issues/936
- https://gist.github.com/Loong0x00/0163c73d9379d6e683d83c2718791048
- https://github.com/hekmon/aiup/blob/main/overclocking/nvvf/README.md
- https://www.loong0x00.com/notes/blackwell-independent-clock-domains
- https://www.guru3d.com/download/nvidia-bios-editor-download-nibitor
- https://www.overclock.net/threads/nvidia-maxwell-kepler-bios-editing-thread-gtx-2xx-to-9xx-now-supported.1467851
- https://www.pizzaundervolt.com/maxwell-bios-editing-guide

V100-specific:

- https://github.com/scvxzf1/v100-vbios-research
- https://github.com/The-Geek-Freaks/nvdriver-v100-overclock
- `/home/master/v100-pll/FINDINGS.md`
