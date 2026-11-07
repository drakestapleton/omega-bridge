# Audit scope

Written for an outside, independent security audit. Candidate revision:
`d8174eddf953ad53e16f19eb5841459df99e24bb` (`main` after #74 and #77, 2026-11-06). This is a
**candidate only, pending Drake's release-candidate choice**; the outside reviewer is chosen by
Drake and agent reviews do not count as the independent review. Everything below is taken from the
repository's own files at that revision. Every CPU command under "Run every test" was run from a
clean clone of that revision on 2026-11-06, except the two framework commands (`pytorch/`,
`attach/torch/build.sh`), which were added on 2026-11-07 and run then at #81 `d9791209`, whose code
is identical to `d8174edd`. The two device commands are NOT_RUN on the candidate. The logs, the
exit-code tables and the tool versions are in `evidence/audit/2026-11-06-d8174edd/` and
`evidence/audit/2026-11-07-pr-heads/`. The previous run, of `2954d46` on 2026-11-05, stays
in `evidence/audit/2026-11-05-2954d46/`. Items marked NOT_RUN were not executed.

Refresh, 2026-11-07: `main` is still `d8174edd`. Three open PRs change what a reviewer reads and
runs: #78 (`07f276fc`, GB10 device window), #79 (`6d5c0ddb`, physical x86 receipt checker) and
#81 (`d9791209`, torch docs). Their commands were run from fresh clones of those exact heads; see
"Open changes on top of the candidate" below and `evidence/audit/2026-11-07-pr-heads/`. The
release-candidate revision is still to be chosen. It should be a `main` commit that contains
whichever of these PRs merge, and this document's clean-clone run is repeated at that commit
before it goes to the outside reviewer.

## What this repository is

Omega Bridge is a compiler written in Omega that emits executable C (GNU C11, POSIX) and Python 3
from a checked, bounded subset of Omega (ABI v0). `src/native.om` generates C bindings so C, C++,
Python, Rust, Zig and Go can call machine code produced by the seeded Omega compiler (native call
ABI v1 for OM-1 units and ABI v2 for OM-2 units, `docs/NATIVE-ABI.md`). `tools/native
--freestanding` emits an AArch64 object with no hosted runtime for pure integer-scalar OM-1 units
and, since #45, for OM-2 units without host effects (outputs `freest` and `fapic`).
`tools/native --target x86linux` emits hosted x86-64 SysV Linux bindings from a separately pinned
x86 compiler; that path is EXERCISED under emulation only (`evidence/native-x86-be8c5130.json`)
and native x86-64 execution is NOT_RUN. `src/gpu_adapter.om` is an opt-in GPU adapter that
negotiates and admits artifacts; it opens no device and converts no host program. `max-cpu/` runs
an Omega kernel as a Modular MAX 26.7.0 CPU custom op (status EXERCISED on a host CPU;
`evidence/MAX-CPU/README.md`). `pytorch/` is an opt-in `torch.compile` backend that runs a
fixed set of Omega kernels (`pytorch/kernels/*.om`) through the native binding on the host CPU,
about 66 times slower than eager PyTorch on one core (median per-round ratio 65.86 over 30
rounds in `evidence/omega-torch-m1/timings-low.json`; #81 states this in `docs/OMEGA-TORCH.md`). `attach/torch/` loads a
CUDApp-built `libcudapp_attach.so` into PyTorch with `ctypes`; `build.sh` refuses an archive
without `omega_gpu_gemm_ex`. The default target is Linux AArch64. There is no C or
Python input frontend. The Python under `tests/` and `conformance/` is test infrastructure and
does not ship. Status: local differential tests and caller demos; independent review required
before release.

## What to review, in priority order

1. `src/toc.om`. Lexer, type and name tables, typed expression nodes, and the C and Python
   emitters. Check that every runtime check in the source language (array bounds, signed
   overflow trap 1, division trap 2, shift trap 7, loop guards, 128-active-call limit) is emitted
   in both targets, that capacity exhaustion refuses with error 13, 14, 23 or 24 and writes no
   partial output, and that refused features (`docs/CAPABILITIES.md`) are refused.
2. `tools/bridge`. The shell entry point snapshots the input once, runs the pinned seed's
   whole-unit check, then generates from the same bytes, and refuses to run if
   `build/compiler.sha256` no longer matches. Check the snapshot cannot be swapped (time of check
   to time of use) and that output reaches stdout only after success.
3. `src/native.om` and `docs/NATIVE-ABI.md`. Generated C bindings for foreign callers: argument
   and length marshalling, aliasing of inputs and results, stack size requirement (eight MiB),
   BTI on C callers.
4. `src/gpu_adapter.om` and `docs/GPU-ADAPTER.md`. A `key=value` wire protocol on stdin/stdout.
   Check that unknown, duplicate or out-of-order keys are refused, that `REFUSE` is final, and
   that the adapter never returns a device pointer, address or handle.
5. `tools/bootstrap.sh`, `tools/build.sh`, `tools/build-gpu-adapter.sh`. Supply chain: fetch of
   the pinned Omega commit, seed growth, fixpoint check, and sha256 enforcement of `OMEGA_SEED`.
6. `tools/run-device-window.sh` and `conformance/`. Device-run wrapper (AGENTS.md: never resets
   the GPU, changes the driver or touches a serving process) and the Omega versus Modular MAX
   conformance test suite.
7. Test integrity: `tools/test.sh`, `tests/differential.py`, `tests/refusals.py`,
   `tests/attachments.py`, `tests/controls.py`, `tests/robustness.py`, `tests/native/run.sh`,
   `tests/native/v2/run.sh` (ABI v2 and freestanding), `tests/native/kinds.sh` (f32 and ushort
   array kinds), `tests/native/test_freestanding.py`, `tests/native/x86/run.sh` (x86linux,
   EMULATED), `tests/native/test_build_failures.sh`, `tests/native/float.py`,
   `tests/seeded.py`, `tests/seeded_float.py`, `tests/seeded_views.py`,
   `tests/seeded_runtime_views.py`, `tests/seeded_next.py`, `tests/freest.py`,
   `tests/freest_views.py`, `tests/gpu/test_gpu_adapter.py`, `max-cpu/run.sh`,
   `max-cpu/test_run_evidence.py`, `pytorch/tests/test_omega_torch.py` and
   `attach/torch/test_cudapp_torch.py` (GB10 only). `tests/native/test_freestanding_aggregate.py`
   is a CUDApp composition qualification script (`docs/NATIVE-ABI.md`); it needs a CUDApp
   regalloc tree and core roots and is not part of the default list.
8. Framework attachments: `pytorch/omega_torch/__init__.py` (graph capture, which ops it lowers
   and which it refuses, ctypes marshalling of tensors) and `attach/torch/cudapp_torch.py` plus
   `attach/torch/build.sh` (library loading and the exported-symbol gate).

`.github/workflows/ci.yml` (added by the audit-readiness change) replays the compiler from
source with `tools/bootstrap.sh` and runs `sh tools/test.sh` on a GitHub-hosted arm64 runner;
`tests/gpu` stays NOT_RUN there. A second job publishes an SPDX SBOM artifact. Every action is
pinned by commit sha and the token is read-only.

## Trust boundaries

- Untrusted input: the `.om` source given to `tools/bridge` (below 65,536 bytes), requests on the
  GPU adapter's stdin, and arguments passed by foreign callers to generated bindings.
- Trusted: the pinned seed compiler (sha256 enforced) and the Omega source commit it grows from;
  the C compiler and Python interpreter that consume generated output.
- The README tells users to inspect generated output before linking or importing it. Conversion
  writes isolated temporary build files and never installs or replaces an application.
- Isolated: the GPU adapter has no daemon, no environment hook, no network, no telemetry and no
  install path.
- Framework attachments (opt-in, not part of the converter):
  - `pytorch/omega_torch` trusts the compiler named by `OMEGA_OMC`, which is checked against a
    pinned sha256, the binding generator it compiles from `src/native.om` into the cache, the host `cc`, and the kernel and
    cache directories (`OMEGA_TORCH_KERNELS`, `OMEGA_TORCH_CACHE`). A shared library already in
    the cache is loaded without re-hashing its bytes. The cache key is a hash of the unit source,
    the compiler digest and `src/native.om`, not of the library. The cache must be owned by the
    caller and not writable by anyone else.
  - Both attachments trust PyTorch's graph capture and guards.
  - `attach/torch/cudapp_torch.py` loads `CUDAPP_TORCH_LIB` with `ctypes` at import. The library,
    its CUDApp source revision and its ABI are trusted. `attach/torch/build.sh` checks that one
    symbol (`omega_gpu_gemm_ex`) exists; that is not provenance or ABI checking.

## Threat model summary

- Assets: the safety properties of the Omega source (bounds, overflow, loop guards) carried into
  generated C and Python; the integrity of the compiler chain; callers' memory.
- Attackers considered: a hostile or malformed `.om` input; a hostile GPU adapter request; a
  substituted seed compiler; byte-prefix truncations and capacity-exhausting sources (225 cases in
  `tests/robustness.py` per `evidence/README.md`).
- Defended: whole-unit validation before either backend; refusal instead of partial output;
  pinned compiler digests; checked bounds in generated code; differential testing of native vs C
  (UBSan) vs Python, with AddressSanitizer on bounds mutants.
- Not defended / explicitly out of scope (from the repository's own text): no independent
  checker2 receipt, independent compiler audit, diverse double compilation, cross-architecture
  verification, installer or public-release qualification; the bootstrap fixpoint is not DDC;
  native and generated stack exhaustion thresholds differ; Python uses its host heap; no speedup
  claim; GPU hardware execution NOT_RUN.

## Build from source at a pin

Needs Linux AArch64, `git`, `sh`, `file`, `sha256sum`, `gcc` and `python3`. The bootstrap uses no
C compiler, assembler or linker.

- Omega source commit (`docs/PROVENANCE.md`): `29b12760f4c962606411d6bf25032aedef063301`.
- Bootstrap seed `build/bootstrap/omc` sha256:
  `191b776ef98821597c3e30655da6d680a9b66edbc9ceaca3c39c61ea6df098e9`.
- Seeded compiler for native call tests (`OMEGA_NATIVE_OMC`, omega-mv `seed/out/omc`) sha256:
  `734f0a39319fbfa930bcc62cb30dbf06d47d78e126372b74f5baf478e6126b61`.

```sh
sh tools/bootstrap.sh     # ends with: bootstrap fixpoint RC=0
tools/build.sh            # builds build/bridge from src/toc.om
```

`OMEGA_SOURCE` may point at an existing Omega checkout (read only); otherwise the bootstrap needs
network access to the upstream repository. On a shared build host the README prefixes commands
with `quiet-build`; without it, run the scripts directly.

## Run every test

Each command below lists every environment variable it reads; the values CI uses are in
`.github/workflows/portable.yml`. `OMC` is omega-mv `seed/out/omc` (sha256 `734f0a39…`, the
`PIN` line of `tools/native`), `OMC2` is omega-mv `hoist/865-main` @ `7286d61d`
(`07820046…`), `HOST_OMC2` is #1008 @ `2992a68b` (`c000ec02…`), `XOMC` is the x86
compiler (the `X86_PIN` line, `be8c5130…`), `SOMC` is the
seeded compiler for `tests/seeded*.py`, `tests/freest*.py` and the `FLOAT_PIN` line of
`tools/native` (omega-mv `e5b32567`, `2c824805…`), and `NEXT_OMC` is the draft-1049 compiler
pinned by `tests/seeded_next.py` and `OMEGA_NATIVE_FLOAT_PROFILE=next` (`d89bdc08…`).
The three native-v2 compiler roles are digest-checked. `DEVICE_OMC2` is the context-format
compiler (`b8f8f137…`); `DEVICE_SOURCE` is its `seed/omc/omc.om`, checked by rebuilding the fingerprint.
Exact pins and seed-only rebuilds: [AArch64 qualification](docs/NATIVE-ABI.md#aarch64-qualification).
The first block is CPU-only. On the shared Spark, run each of its commands with
`CUDA_VISIBLE_DEVICES=` (empty) inside
`bwrap --dev-bind / / --dev /dev --proc /proc -- taskset -c 10-14 nice -n 10`. The fresh `/dev`
hides the GPU device nodes, so the second block cannot run there.

```sh
tools/test.sh
python3 tests/attachments.py
OMEGA_NATIVE_OMC=$OMC sh tests/native/run.sh
OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_OMC2=$OMC2 OMEGA_NATIVE_HOST_OMC2=$HOST_OMC2 OMEGA_NATIVE_DEVICE_OMC2=$DEVICE_OMC2 OMEGA_NATIVE_OMC2_SOURCE=$DEVICE_SOURCE sh tests/native/v2/run.sh
python3 tests/native/v2/test_verdict.py
OMEGA_NATIVE_OMC=$OMC sh tests/native/kinds.sh
OMEGA_NATIVE_OMC=$OMC sh tests/native/g1/run.sh
OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_X86_OMC=$XOMC QEMU_X86_64=/path/to/qemu-10.0.14/qemu-x86_64 \
  OMEGA_NATIVE_X86_PYTHON=/path/to/x86/python3.12 OMEGA_NATIVE_X86_LIBPATH=/path/to/x86/python/lib \
  sh tests/native/x86/run.sh
OMEGA_NATIVE_OMC=$OMC ZIG=/path/to/zig GO=/path/to/go sh tests/native/test_build_failures.sh
<same five x86 variables> OMEGA_NATIVE_X86_BAD_QEMU=/path/to/qemu-8.2.2/qemu-x86_64 \
  python3 tests/native/x86/test_build_failures.py
OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=build/bootstrap/omc python3 tests/seeded.py
OMEGA_SEEDED_OMC=$SOMC python3 tests/seeded_float.py
OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=build/bootstrap/omc FREEST_CUDAPP_ROOT=/path/to/CUDApp \
  python3 tests/freest.py
<same three> CC=x86_64-linux-gnu-gcc FREEST_RUNNER='qemu-x86_64 -L /usr/x86_64-linux-gnu' \
  python3 tests/freest.py
OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=build/bootstrap/omc python3 tests/freest_views.py
OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=build/bootstrap/omc python3 tests/seeded_views.py
OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=build/bootstrap/omc python3 tests/seeded_runtime_views.py
OMEGA_SEEDED_NEXT_OMC=$NEXT_OMC python3 tests/seeded_next.py
OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_FLOAT_OMC=$SOMC ZIG=/path/to/zig GO=/path/to/go python3 tests/native/float.py
OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_FLOAT_PROFILE=next OMEGA_NATIVE_FLOAT_NEXT_OMC=$NEXT_OMC \
  ZIG=/path/to/zig GO=/path/to/go python3 tests/native/float.py
OMEGA_SEED=build/bootstrap/omc sh tools/build-gpu-adapter.sh
python3 tests/gpu/test_gpu_adapter.py
MAXPY=/path/to/venv/bin/python conformance/run.sh      # needs ../../cudapp built: make all
python3 max-cpu/test_run_evidence.py
MAXPY=/path/to/venv/bin/python OMEGA_REPO=/path/to/omega-mv max-cpu/run.sh
CUDA_VISIBLE_DEVICES= OMEGA_OMC=$SOMC /path/to/torch-venv/bin/python -m unittest -v pytorch/tests/test_omega_torch.py
sh attach/torch/build.sh /path/to/CUDApp/build-pic/libomega_gpu.a /path/to/libcudapp_attach.so
```

Device commands: GB10 only, inside an authorized exclusive `spark-window` lease, not under the
`bwrap --dev /dev` wrapper. `tools/run-device-window.sh` (as changed by #78) opens and closes its own lease
and reads `CUDAPP` (default `../cudapp`), `CUBIN_DIR` (default `$CUDAPP/build/window-cubins`,
exported on the CPU first with the commands in the script header), `CUDAPP_TORCH_LIB`, `PYTHON`
(an interpreter with torch), `MAXPY`, `PAIRS` and `SPARK_WINDOW`. Check it first with
`CUDA_VISIBLE_DEVICES= sh tools/run-device-window.sh --ledger <ID> --dry-run`.

```sh
MAXPY=/path/to/venv/bin/python conformance/run.sh --device
CUDAPP_TORCH_LIB=/path/to/libcudapp_attach.so PYTHON=/path/to/torch-venv/bin/python \
  MAXPY=/path/to/venv/bin/python sh tools/run-device-window.sh --ledger <ID>
```

- `tests/native/run.sh` prints `NATIVE-CALL PASS` only after all seven required callers build and
  run; a missing toolchain prints NOT_RUN and exits nonzero.
- `tests/native/v2/run.sh` covers ABI v2 (OM-2) bindings and the `--freestanding` objects
  (`tests/native/test_freestanding_om2.py`, step 10b) and host-word gating (section 11). Without
  any required compiler role it exits 2. All three roles are required; the current paired-compiler
  PASS is in `evidence/native-v2-compiler-profile/`; the older audit receipt predates these gates.
- `tests/native/x86/run.sh` and its controls are EMULATED only; physical x86-64 is NOT_RUN. The
  suite refuses a QEMU that fails its `/proc/self/maps` and signal-frame probes; Ubuntu's
  QEMU 8.2.2 is the known-bad oracle used by the refusal control.
- `conformance/run.sh` without `--device` runs the CPU fixtures with `CUDA_VISIBLE_DEVICES=` and
  `conformance/max_runner.py` refuses (exit 2) a CPU run that can see an accelerator. Before
  `2954d46` the CPU run used whatever GPU was visible. `conformance/build.sh` exits 1 with
  `CUDApp library missing` unless the sibling CUDApp (`CUDAPP`, default `../../cudapp`) is built.
- `max-cpu/run.sh` needs `OMEGA_REPO`, an omega-mv clone containing `55f9b0af` and `ec07d25d`.
  `max-cpu/mogg-cache-repro.sh` is an observation script, not a test.
- `conformance/run.sh --device` and `tools/run-device-window.sh` need the NVIDIA GB10 on a DGX
  Spark inside an authorized window.

Results from a clean clone of candidate `d8174edd` on 2026-11-06 (Linux AArch64 host, every step
under `bwrap`, `taskset -c 16,17`, `CUDA_VISIBLE_DEVICES=` and `env -i`; rustc 1.98.1, Go 1.27.3,
Zig 0.13.0, GCC 13.3.0, Python 3.12.3, QEMU 10.0.14 oracle; `evidence/audit/2026-11-06-d8174edd/`,
which also explains every nonzero row):

| Command | Exit | Final line | Label |
|---|---|---|---|
| `tools/bootstrap.sh`, `tools/build.sh` | 0, 0 | `bootstrap fixpoint RC=0` | PASS |
| `tools/test.sh` | 0 | `ALL SUITES RC=0` (113 + 50 + 2 + 7 + 225 = 397 cases, 0 failures) | PASS |
| `tests/attachments.py` | 0 | `attachment cases=2 failures=0 RC=0` | PASS |
| `tests/native/run.sh` | 0 | `NATIVE-CALL PASS (not run: none)` | PASS |
| `tests/native/v2/run.sh` (all three roles) | 0 | `NATIVE-V2 PASS (not run: none)` | PASS |
| `tests/native/v2/test_verdict.py` | 0 | 5 tests OK | PASS |
| `tests/native/kinds.sh` | 0 | `NATIVE-KINDS PASS` | PASS |
| `tests/native/g1/run.sh` | 0 | `G1-CALC PASS (not run: none)` | PASS |
| `tests/native/x86/run.sh` | 0 | `NATIVE-X86 EMULATED PASS (six languages built and run; native x86 NOT_RUN)` | PASS (EMULATED) |
| `tests/native/test_build_failures.sh` | 0 | `PASS native callers: Zig and Go built and executed; no missing languages` | PASS |
| `tests/native/x86/test_build_failures.py` | 0 | `NATIVE-X86 CONTROLS PASS (EMULATED; native x86 NOT_RUN)` | PASS (EMULATED) |
| `tests/seeded.py` | 0 | `SEEDED CONVERTER differential C/Python/native/x86 and pin/arithmetic/ABI controls PASS; device NOT_RUN` | PASS |
| `tests/seeded_float.py` | 0 | `PASS seeded binary32/binary64 byte differential …` | PASS |
| `tests/freest.py`, AArch64 and x86 user-mode | 0, 0 | `PASS direct structural converter refusals …` | PASS |
| `tests/freest_views.py` | 0 | `FREEST-VIEWS PASS` | PASS |
| `tests/seeded_views.py` | 0 | `SEEDED-VIEWS PASS` | PASS |
| `tests/seeded_runtime_views.py` | 0 | `SEEDED-RUNTIME-VIEWS PASS` | PASS |
| `tests/seeded_next.py` (`NEXT_OMC` rebuilt from omega-mv `7e93ca8e`) | 0 | `SEEDED-NEXT PASS` | PASS |
| `tests/native/float.py`, e5 and `OMEGA_NATIVE_FLOAT_PROFILE=next` | 0, 0 | `NATIVE-FLOAT PASS` (C, Python, Rust, Zig, Go all ran) | PASS |
| `tools/build-gpu-adapter.sh`, `tests/gpu/test_gpu_adapter.py` | 0, 0 | `SUMMARY {"checks": 47, "fail": 0}` | PASS |
| `conformance/run.sh` | 0 | `CONFORMANCE HARNESS PASS`; device runs NOT_RUN | PASS |
| `max-cpu/test_run_evidence.py`, `max-cpu/run.sh` | 0, 0 | `OMEGA MAX CPU: PASS (controls green, negatives red as expected)` | PASS |
| Control: `tests/native/v2/run.sh` without `HOST_OMC2` | 2 | `set OMEGA_NATIVE_HOST_OMC2 …` | red as expected |
| Control: `tests/native/x86/run.sh` with QEMU 8.2.2 | 1 | `NOT_RUN QEMU-ORACLE-UNUSABLE sigframe …` | red as expected |
| Control: `tests/native/float.py` with the baseline compiler as float compiler | 1 | `float omc sha256 734f…, pinned 2c82…` | red as expected |
| `conformance/run.sh --device`, `tools/run-device-window.sh` | — | GPU window not authorized | NOT_RUN |

The two framework rows were not in the 2026-11-06 run. They were run on 2026-11-07 from a fresh
clone of #81 `d9791209`, whose `pytorch/`, `attach/`, `src/`, `tools/` and `tests/` are identical
to `d8174edd` (`git diff --stat` empty), with the same host rules on cores 10 and 11
(`evidence/audit/2026-11-07-pr-heads/`):

| Command | Exit | Final line | Label |
|---|---|---|---|
| `pytorch/tests/test_omega_torch.py` (`OMEGA_OMC` = `2c824805…`, torch 2.14.0) | 0 | `Ran 22 tests`, `OK` | PASS |
| Control: same with the `734f0a39…` compiler | 1 | `FAILED (errors=3)` | red as expected |
| `attach/torch/build.sh` with CUDApp `b774723f` `build-pic/libomega_gpu.a` | 0 | `BUILT`, `libcudapp_attach.so` `9ab55c77…` | PASS (build only) |
| Control: `attach/torch/build.sh` with an archive lacking `omega_gpu_gemm_ex` | 1 | `FAIL … has no omega_gpu_gemm_ex` | red as expected |

## Open changes on top of the candidate (refresh 2026-11-07)

None of these is merged. Each row was run from a fresh clone of the exact head named; the
logs and the results table are in `evidence/audit/2026-11-07-pr-heads/`.

| PR | Head | Files a reviewer must add | Commands (fresh clone) | Result |
|---|---|---|---|---|
| #78 (DRA-105) | `07f276fc80c85217cf6c266b35527b2e13906081` | `tools/run-device-window.sh`, `conformance/max_runner.py`, `MISSION-REPORT.md` §3a, `evidence/device-window/` | `CUDA_VISIBLE_DEVICES= sh tools/run-device-window.sh --ledger <ID> --dry-run` and its eight refusals; `conformance/run.sh`; `tools/test.sh` | dry-run PASS after the cubin export, refusals red for the stated reason, `CONFORMANCE HARNESS PASS`, `ALL SUITES RC=0`; the 16 exported files (2 cubins, 14 sidecars) and every CUDApp input byte-identical to #78's records |
| #79 (DRA-104) | `882e3c061723205fbaf34c8a949e1be3451ac9e7` | `tests/native/x86/check_physical_receipt.om` (replaces the Python checker), `tests/native/x86/check_receipt_test.om`, `tests/native/x86/receipt-fixtures/`, `docs/NATIVE-X86-PHYSICAL.md` | `"$OMEGA_SEEDED_OMC" < tests/native/x86/check_receipt_test.om > /tmp/crt && chmod +x /tmp/crt && mkdir /tmp/crtwd && /tmp/crt "$OMEGA_SEEDED_OMC" /tmp/crtwd` (seeded omc `2c824805…`; the Portable CI step) | `CHECK-RECEIPT-TEST PASS (18 golden outputs, 7 scratch cases, 2 of 2 checker mutants caught)`; the accept path and forged-receipt controls are committed fixtures (F1 fixed at this head). The `6d5c0ddb` run in `evidence/audit/2026-11-07-pr-heads/` (every receipt REJECTED, crumbs STALE 3 of 12, F2) predates this head |
| #81 (DRA-103) | `d9791209a3c0b4b6893a7bcdd6ab9d761e232182` | `docs/OMEGA-TORCH.md` | the two framework rows above | PASS; controls red |

Device rows: on the candidate they are NOT_RUN. On #78 they are EXERCISED (not QUALIFIED) in
GB10 window `20261107T030848Z-b5d44f` at bridge `43ab4751`, all 10 rows exit 0
(`evidence/device-window/README.md` on that branch). `07f276fc` adds only docs, evidence and crumbs
to `43ab4751`. Window 2 on the same branch had two unexplained `CUDA_ERROR_OUT_OF_MEMORY` failures
at context creation; they are kept as FAIL.

Agent findings from this refresh (none is a defect in shipped code), each with an owner:

- F1 (#79): stage each checker fixture under the required receipt name
  (`native-x86-physical-<pin8>.json`) with its four logs beside it. Commit the synthetic accept
  fixture, labelled not-evidence, and run the checker controls from `tools/test.sh`.
- F2 (#79): add a `crumb compile .` commit.
- F3 (desk): #78, #81 and this branch each recompiled the root `.crumb`. A later merge conflicts
  there only; take either side and commit `crumb compile .` (12 current in the trial merges, with
  this branch at `f2e2f449` and at `400be39e`).
- F4 (this branch): the framework attachments were missing from this document; added above.
- F5 (#78): `tools/run-device-window.sh` refuses an existing evidence directory with a check
  followed by `mkdir -p`, which is not atomic. Concurrent runs with one new ledger id could mix
  output. Use a failing `mkdir` and add a concurrent-invocation control.
- F6 (this branch, raised by the `reviewer` profile on `400be39e`): the device commands had been
  placed under the GPU-hiding `bwrap` wrapper, the PyTorch command lacked
  `CUDA_VISIBLE_DEVICES=`, the next-profile float command was missing, and the framework trust
  boundaries were unstated. All four are fixed above. The refresh's first cubin comparison
  recorded `rc=0` unconditionally; it is replaced by a strict comparison with negative controls
  (`evidence/audit/2026-11-07-pr-heads/part3/`).

## Known limitations and NOT_RUN

- Capacity limits: 32 functions, four parameters, eight globals, eight-character names, 262,144
  bytes of output, 32 KiB local arrays per function.
- Text constants, floats, heap, concurrency, external calls and other targets are refused.
- Native differential tests share the seed's checker; they are not independent frontends
  (`docs/PROVENANCE.md`).
- Intermediate red logs in `evidence/` are development traces; the final qualification is the
  final manifest plus final gate output.
- GPU hardware load and execution: NOT_RUN (`docs/GPU-SUPPORT-MATRIX.md`).

## Dependencies and provenance

- No lockfile. No compiler binary is committed; the bootstrap rebuilds it from source.
- `src/toc.om` was recovered from omega `seed/toc/toc.om` at the pinned commit; original digest in
  `docs/RECOVERY.json`. Inherited fixtures come from omega `seed/rung4/tests/` at the same commit.
- Test oracles: GCC with UBSan and ASan, Python 3, Modular MAX for conformance and `max-cpu/`,
  the Rust, Zig, Go and C++ caller toolchains, `x86_64-linux-gnu-gcc`, the QEMU 10.0.14 x86
  user-mode oracle and the sibling CUDApp build. They do not ship.
- External services: GitHub fetch of the pinned Omega commit at bootstrap; Python package index
  for the MAX venv, if built.

## Evidence

Raw logs and manifests live in `evidence/` (numbered red and green logs, `manifest.json`,
`differential-results.json`, `control-results.json`, `files.sha256`, `native-call-v1/`,
`MAX-INTEROP/`, and the clean-clone runs of this document in `audit/2026-11-06-d8174edd/`
(candidate), `audit/2026-11-07-pr-heads/` (open PR heads and the framework rows) and
`audit/2026-11-05-2954d46/` (previous revision)).
AGENTS.md: keep the failing log beside the passing one, and never rewrite an
existing evidence log. Cross-repository receipts, where filed, belong under
`aien-dev/aien-receipts` `omega-bridge/<sha>/`; whether any exist is unknown from the repository.
Receipts are append-only and never edited.
