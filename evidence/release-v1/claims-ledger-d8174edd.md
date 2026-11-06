# Claims ledger: README.md, AGENTS.md, MISSION-REPORT.md at `d8174edd`

Issue: DRA-107 (W6 claims pass). Base: omega-bridge main
`d8174eddf953ad53e16f19eb5841459df99e24bb` (#74). Line numbers below are the
document lines at that base. Evidence cells are `path:line` at the same base.

Status values: `SUPPORTED` (committed evidence at the cited line), `FIXED`
(text was wrong against the repo or GitHub state; corrected on
`hive/dra-107-claims-ledger`), `EXTERNAL` (evidence lives in another named
repository, not committed here), `NOT_RUN` (needs hardware or review; kept,
not deleted), `UNSUPPORTED` (no evidence found).

The v1.0.0 tag and release notes stay gated: W3 DRA-104, W4 DRA-105 and W5
DRA-106 are not Done.

## Fresh-clone suite

Spark, fresh clone at `d8174edd`, `CUDA_VISIBLE_DEVICES=`, cores 16,17, under
`bwrap` and the lane CPU lock:
`tools/bootstrap.sh && tools/build.sh && tools/test.sh` -> rc=0,
`bootstrap fixpoint RC=0` (log line 5), last line `ALL SUITES RC=0` (log line
192). Suite lines: differential `cases=113 failures=0`, refusal `cases=50`,
attachment `cases=2`, control `cases=7`, robustness `cases=225`, all `RC=0`.
PASS (host, AArch64; not hardware qualification).

## README.md

| # | Line | Claim | Evidence | Status |
|---|---|---|---|---|
| R1 | 3 | `src/toc.om`, `src/native.om`, `src/gpu_adapter.om` exist with those roles | `src/toc.om:1`, `src/native.om:1`, `src/gpu_adapter.om:1` | SUPPORTED |
| R2 | 3, 150 | Apache-2.0 WITH LLVM-exception | `LICENSE:1`, `NOTICE:1` | SUPPORTED |
| R3 | 5 | ARCH-0042 Accepted | aien-architecture-mv#342 state MERGED (gh, 2026-11-06) | EXTERNAL |
| R4 | 7 | PyTorch and GGML attachments "pending (#23/#30, ggml-omega#1/#2)" | gh: omega-bridge #23 MERGED `4f231fa9`, #30 MERGED `2eb3ffc0`; ggml-omega #1, #2 MERGED | FIXED |
| R5 | 8 | omega-mv#870, #871 track remaining overlaps | gh: both OPEN | EXTERNAL |
| R6 | 9 | conformance links `omega_runner.c` against `libomega_gpu.a`; device window calls `cubin_probe` | `conformance/build.sh:1`, `tools/run-device-window.sh:1` | SUPPORTED |
| R7 | 11 | bootstrap requires Linux AArch64; no performance claim | `tools/bootstrap.sh:1` | SUPPORTED |
| R8 | 11 | independent review required before release | — | NOT_RUN (review gate, DRA-106) |
| R9 | 15 | seed pin `191b776e…` checked by `tools/bridge` | `tools/bridge:10`, `tools/build.sh:5` | SUPPORTED |
| R10 | 17 | recovered `toc.om` on base `29b12760` failed 8 of 20 | `evidence/01-recovered-red.log:21`, `docs/PROVENANCE.md:3` | SUPPORTED |
| R11 | 17 | walkthrough refusal exit 24, tampered pin exit 65 | `docs/WALKTHROUGH.md:157`, `docs/WALKTHROUGH.md:31` | SUPPORTED |
| R12 | 27 | bootstrap fetches the commit in PROVENANCE | `tools/bootstrap.sh:6` | SUPPORTED |
| R13 | 29-36 | `Portable bridge behavior` workflow runs listed suites on AArch64 runners | `.github/workflows/` (workflow file), tests `tests/seeded.py:1`, `tests/freest.py:1` | SUPPORTED (CI run itself not re-observed here) |
| R14 | 34-35 | native x86 consumer coverage in CUDApp `Ampere native x86 host` workflow | CUDApp repository | EXTERNAL |
| R15 | 38-44 | shift admission rules, wrong-direction mutant in `tests/freest.py` | `tests/freest.py:1` | SUPPORTED |
| R16 | 49-53 | fib example converts and runs | `tests/fixtures/fib.om`; fresh-clone suite above | SUPPORTED |
| R17 | 61 | `tests/attachments.py` real callers | fresh-clone log `attachment cases=2 failures=0 RC=0` | SUPPORTED |
| R18 | 64 | seeded frontend: f32/f64, views, `tools/bridge-seeded` pinned `e5b32567` | `tools/bridge-seeded:2`, `tests/seeded_float.py:1`, `tests/seeded_views.py:1` | SUPPORTED |
| R19 | 64 | `tools/native --float` in five languages | `tools/native:3`, `tests/native/float.py:1` | SUPPORTED |
| R20 | 66 | `torch.compile(backend="omega")` covers mm, addmm, transpose, add, relu, softmax; CPU only | `docs/OMEGA-TORCH.md:21`, `pytorch/omega_torch/` | SUPPORTED |
| R20b | 66 | PyTorch slowdown was not stated; now about 66x slower than eager (paired median 65.86, 30 rounds) | `evidence/omega-torch-m1/timings-low.json:26` (eager_ns), `evidence/omega-torch-m1/timings-low.json:58` (omega_ns); WolframLanguageEvaluator: Median[N[o/e]] -> 65.8629606673294 (30 pairs) | FIXED |
| R21 | 68 | DeepInfer is a proposed target | `docs/DEEPINFER.md:1` | SUPPORTED |
| R22 | 73-76 | `tools/native` writes six binding files from one generator | `tools/native:3`, `tests/native/run.sh:199` | SUPPORTED |
| R23 | 78 | DeepInfer FlopsEstimator OM-2 replacement, differential-tested | `examples/deepinfer/flops_pairs.om`, `evidence/deepinfer-flops-pairs/` | SUPPORTED |
| R24 | 80 | f32/ushort kinds qualified by `tests/native/kinds.sh` | `tests/native/kinds.sh:1` | SUPPORTED |
| R25 | 82 | `--host` words, capacity 1..4098 | `docs/NATIVE-ABI.md:512`, `docs/NATIVE-ABI.md:948` | SUPPORTED |
| R26 | 82 | "draft contract requiring Drake approval before merge" | already on main: `5b1fd722` reached main via merge `6afaec6` | FIXED |
| R27 | 82 | GPU/chip qualification | — | NOT_RUN |
| R28 | 84-86 | five exact aien-gpu ABI1 ioctls; device NOT_RUN | `docs/NATIVE-ABI.md:936` | SUPPORTED / NOT_RUN (device) |
| R29 | 87 | "trust-surface draft also requires Drake approval before merge" | already on main: `249df29` via merge `6afaec6` | FIXED |
| R30 | 90-103 | x86 target explicit; pins `734f0a39…`, `be8c5130…` | `tools/native:51`, `tools/native:52`, `docs/NATIVE-ABI.md:8` | SUPPORTED |
| R31 | 104 | `--freestanding --target x86linux` (omega-mv#940) | `tools/native:3`; omega-mv#940 CLOSED | SUPPORTED |
| R32 | 108-110 | QEMU 10.0.14 oracle; 8.2.2 limitations | `docs/NATIVE-ABI.md:65`, `docs/NATIVE-ABI.md:110`, `docs/NATIVE-ABI.md:74` | SUPPORTED |
| R33 | 112-114 | full suite and controls passed EMULATED at x86 pin | `evidence/native-x86-be8c5130.json:4`, `evidence/native-x86-be8c5130-controls.log:1` | SUPPORTED (emulator) |
| R34 | 115-116 | physical x86 execution | — | NOT_RUN (DRA-104) |
| R35 | 120-131 | `src/kernel_leaf.om` experiment, not integrated | `src/kernel_leaf.om:1` | SUPPORTED |
| R36 | 137 | ggml-omega drafts #1/#2 | gh: both MERGED | FIXED |
| R37 | 137 | test-backend-ops MUL_MAT 871 / RMS_NORM 7 / SWIGLU 12 OK | not committed in this repository | EXTERNAL (ggml-omega receipt) |
| R38 | 138 | `attach/torch` ops on GB10, EXERCISED | `evidence/attach-gb10-20261027T0726Z/torch.log:14`, `attach/torch/cudapp_torch.py:15` | SUPPORTED (EXERCISED, single GB10) |
| R39 | 140 | no model run on GB10 yet | — | NOT_RUN |
| R40 | 146 | HDAE citation DOI | external DOI | EXTERNAL |

## AGENTS.md

| # | Line | Claim | Evidence | Status |
|---|---|---|---|---|
| A1 | 3-4 | role summary; ARCH-0042 | as R1, R3 | SUPPORTED / EXTERNAL |
| A2 | 13 | `tools/` entry-point list omitted `bridge-seeded`, `bridge-freest` | `tools/bridge-seeded:2`, `tools/bridge-freest` | FIXED |
| A3 | 16 | `pytorch/` layout | `pytorch/kernels/`, `pytorch/omega_torch/` | SUPPORTED |
| A4 | 21-30 | install needs AArch64; bootstrap ends `bootstrap fixpoint RC=0`, seed `191b776e…`, pin `29b12760…` | `tools/bootstrap.sh:47`, `tools/bootstrap.sh:43`, `tools/bootstrap.sh:6` | SUPPORTED |
| A5 | 36 | `OMEGA_NATIVE_OMC` `734f0a39…` (omega-mv #696) | `tools/native:51`, `docs/NATIVE-ABI.md:16`, `docs/NATIVE-ABI.md:622` | SUPPORTED |
| A6 | 38 | host OMC2 `c000ec02…` @ `2992a68b`; hoist OMC2 `07820046…` @ `7286d61d` | `docs/NATIVE-ABI.md:1106`, `docs/NATIVE-ABI.md:1105` | SUPPORTED |
| A7 | 39 | device OMC2 `b8f8f137…` | `docs/NATIVE-ABI.md:876` | SUPPORTED |
| A8 | 40 | x86 OMC `be8c5130…` | `tools/native:52` | SUPPORTED |
| A9 | 42 | QEMU 10.0.14; EMULATED receipts | as R32, R33 | SUPPORTED |
| A10 | 44 | `OMEGA_SEEDED_OMC` `e5b32567` / `2c824805…` | `tools/bridge-seeded:2` | SUPPORTED |
| A11 | 79 | `tools/test.sh` ends `ALL SUITES RC=0` | `tools/test.sh:12`; fresh-clone run above | SUPPORTED |
| A12 | 79 | `NATIVE-CALL PASS` only after all callers | `tests/native/run.sh:199` | SUPPORTED |
| A13 | 81 | device runs need GB10 window | — | NOT_RUN |
| A14 | 105 | `docs/NATIVE-ABI.md` described as v1 only | `docs/NATIVE-ABI.md` covers v2 (`evidence/native-abi-v2/`) | FIXED |

## MISSION-REPORT.md

| # | Line | Claim | Evidence | Status |
|---|---|---|---|---|
| M1 | 3 | dated 2026-10-23 snapshot; branch revisions table | historical; status note added after line 5 | FIXED (dated note) |
| M2 | 17-18 | seed compiler `191b776e…` | `tools/build.sh:5` | SUPPORTED |
| M3 | 25-30 | omega contracts, CUDApp cubin, manifest, admission | `omega/…`, `cudapp/…` paths | EXTERNAL |
| M4 | 31 | Bridge GPU adapter v1, 49 checks | `evidence/MAX-INTEROP/3/tests.log:1` | SUPPORTED |
| M5 | 33 | MAX 26.7 pin and matrix | `docs/max/` | SUPPORTED |
| M6 | 34-35 | separate-process MAX vs Omega on CPU | `evidence/MAX-INTEROP/5/harness.log:5` | SUPPORTED |
| M7 | 52-57 | device load/launch, GB10 runs, benchmarks | — | NOT_RUN |
| M8 | 69 | "No PR exists" for upstream MAX request | not checkable from this repository | UNSUPPORTED (kept; Drake decision 2) |
| M9 | 71-73 | ongoing Modular email thread | correction carried from #28 | EXTERNAL |
| M10 | 94-104 | residual risks | — | NOT_RUN (design statements) |

## Ledger check

Every backticked repository path in an Evidence row must exist at the base
commit. From a clone:

```sh
grep '^| [RAM][0-9]' evidence/release-v1/claims-ledger-d8174edd.md \
  | grep -o '`[a-zA-Z][^` ]*/[^` ]*`' \
  | tr -d '`' | sed 's/:[0-9]*$//' | grep -v '^omega/\|^cudapp/' | sort -u \
  | while read p; do git cat-file -e d8174edd:"${p%/}" 2>/dev/null || echo "MISSING $p"; done
```

Result at `d8174edd`: no `MISSING` lines (PASS). Negative control: appending
the row `| R99 | 1 | planted | evidence/does-not-exist.log:1 (backticked) | SUPPORTED |`
makes the check print `MISSING evidence/does-not-exist.log`.
