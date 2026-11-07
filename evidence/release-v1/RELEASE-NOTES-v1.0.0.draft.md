# Omega Bridge v1.0.0 release notes (DRAFT, not released)

Status: DRAFT prepared by the DRA-107 claims pass on main `d8174edd`. Nothing is
tagged or published. The tag waits on W3 DRA-104 (physical x86), W4 DRA-105
(GB10 device rows), W5 DRA-106 (outside independent review) and the desk merges
of #78, #79, #81, #82 and this branch (#80). Before release, replace every
`d8174edd` line reference with the release-candidate head and re-run
`build/claimcheck tag` (see `README.md` in this directory).

Omega Bridge is Omega's compatibility gateway: it converts a checked, bounded
Omega subset to C and Python, generates native bindings so six languages call
compiled Omega, attaches frameworks, and admits GPU artifacts without running a
kernel. It owns compatibility, not computation (omega-mv) or GPU execution
(CUDApp), per ARCH-0042. Evidence labels: EXERCISED (ran, receipt committed),
EMULATED (ran under QEMU), EXTERNAL (receipt in another repository), NOT_RUN.
No speedup and no universal conversion is claimed.

## What is in v1.0.0, with evidence

Each line names the claims-table row (`claims.tsv`) and its receipt.

### Conversion (`src/toc.om`, `tools/bridge`)

- Checked scalar subset to C and Python with native-equal output, exit status
  and trap codes; refusals write nothing. EXERCISED on Linux AArch64:
  differential `cases=113 failures=0 RC=0`, refusals `cases=50`, attachments
  `cases=2`, controls `cases=7`, robustness `cases=225`
  (`fresh-clone-d8174edd-rehearsal.log`, rows R1, R16, R17). The recovered
  emitter's red run, 8 of 20 failing, is kept (`evidence/01-recovered-red.log`,
  R10).
- Source-only bootstrap of the pinned seed `191b776e…`, fixpoint checked
  (`bootstrap fixpoint RC=0`, A4; pins R9, R12, M2). Linux AArch64 only (R7).
- Additive seeded C frontend (f32/f64, views): EXERCISED
  (`evidence/typed-views-seeded-device-free.log`, R18). Shift admission with a
  wrong-direction negative control (R15).

### Native call bindings (`src/native.om`, `tools/native`)

- One generator writes the library and C/C++, Python, Rust, Zig and Go
  bindings: `NATIVE-CALL PASS (not run: none)` with the BTI caller
  (`evidence/native-call-v1/run.log`, R22, A12).
- Typed float scalars in five languages (`NATIVE-FLOAT PASS`, R19); f32/ushort
  array kinds (R24); native ABI v2 (A14).
- `--host` words: nine host words named in the identity, contexts to capacity
  4098, device-word qualification with 5 ioctl controls; chip NOT_RUN (R25,
  R25b, R25c, R28).
- x86-64 SysV Linux output at pin `be8c5130…`: full suite and mismatched-pin and
  toolchain controls EMULATED under QEMU 10.0.14 (R30, R31, R33, R33b, A8).
  Physical x86: NOT_RUN at this draft (R34, gate G1).

### Framework attachments

- PyTorch `torch.compile(backend="omega")`, six float32 ops on CPU, 22 tests
  OK; about 66x slower than eager (median of 30 paired ratios 65.86, Wolfram;
  R20, R20b).
- PyTorch `attach/torch` (`cudapp::mm`, `cudapp::swiglu`) EXERCISED on one GB10
  (`evidence/attach-gb10-20261027T0726Z/torch.log`, R38).
- llama.cpp/ggml through ggml-omega: test-backend-ops on the GB10, MUL_MAT 871,
  RMS_NORM 7, SWIGLU 12 OK, 0 FAIL (EXTERNAL, ggml-omega `a30322c9`, R37); one
  16-token greedy CPU vs `OmegaGB10` comparison (EXTERNAL, R39). GGML issue #10
  in v1 is DRA-100 decision 4 (open).
- DeepInfer FlopsEstimator pair helpers replaced by an OM-2 unit,
  differential-tested (R23).
- Modular MAX: GPU adapter v1, 49 checks (M4); separate-process MAX vs Omega
  harness PASS on CPU; matmul outputs equal, GQA against the fp64 oracle (M6, M6b, M6c). MAX CPU route: DRA-102 (Done).

### GPU boundary

- `src/gpu_adapter.om` negotiates and admits artifacts and runs no kernel.
  GB10 device rows: NOT_RUN at `d8174edd` (M7); DRA-105 window evidence lands
  with #78 (gate G2). Chip qualification: NOT_RUN (R27, A13).

## Not in v1.0.0 (DRA-100 proposed list, decision 5 open)

#6, #7 in-MAX native GPU execution; #3 AMD/Intel/Metal adapters; #29, #21
proposed features; #42 CUDA Driver ABI export; #2 inference consolidation; #43
retiring first-party host code.

## Independent review

Required before release (R8). Agent reviews do not count. Outside reviewer:
DRA-100 decision 3 (Drake). Record: `evidence/release-v1/independent-review.md`
(gate G3).

## Acceptance at the tag

From a fresh clone at the tag:
`tools/bootstrap.sh && tools/build.sh && tools/test.sh` must end
`ALL SUITES RC=0`, and `build/claimcheck tag` (seeded `tools/claimcheck.om`) must print
`TAG-READY yes`. The log goes to `evidence/release-v1/fresh-clone-v1.0.0.log`
in a follow-up commit on main (a commit cannot contain the log of a clone of
itself). Pre-tag rehearsals: `fresh-clone-d8174edd-rehearsal.log` and the
revision 2 rehearsal in this directory.
