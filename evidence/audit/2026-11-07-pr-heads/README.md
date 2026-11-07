# Audit refresh, 2026-11-07: the open PR heads on top of candidate d8174edd

`AUDIT_SCOPE.md` names `d8174eddf953ad53e16f19eb5841459df99e24bb` as the candidate, and `main` is
still that commit. Three open PRs change what a reviewer has to read and run. This directory
holds a fresh-clone run of the commands those PRs add or change, each at the PR's exact head:

| PR | Head | Issue | What it adds to the review |
|---|---|---|---|
| #78 | `07f276fc80c85217cf6c266b35527b2e13906081` | DRA-105 | `tools/run-device-window.sh` (one exclusive lease, closes by id, never overwrites evidence), `conformance/max_runner.py` (GPU inputs moved to the device), GB10 evidence `evidence/device-window/L939*` |
| #79 | `6d5c0ddbf39c54346d33d1c7eb19ee9458621e6f` | DRA-104 | `tests/native/x86/check_physical_receipt.py`, `docs/NATIVE-X86-PHYSICAL.md` |
| #81 | `d9791209a3c0b4b6893a7bcdd6ab9d761e232182` | DRA-103 | `docs/OMEGA-TORCH.md` (66x slowdown stated), CPU recheck evidence; no code change |

Status: EXERCISED on one Linux AArch64 host (spark-b87b). This is not the independent review.
Agent reviews, including the `reviewer` profile verdict linked from DRA-106, do not count as the
outside review, and the outside reviewer is Drake's choice (decision 3). No GPU was opened: every step ran with
`CUDA_VISIBLE_DEVICES=` (empty), and `spark-window status` reported `no window open` before and
after both parts. The GB10 rows themselves are #78's committed window evidence, not re-run here.

## How it ran

- Fresh `git clone --filter=blob:none` of each head, `git status --porcelain` empty before and
  after (`part1/ENV`, `part2/SUMMARY`). Sibling CUDApp clone at `b774723f` (the revision #78's
  windows used), built CPU-only with `make cubin-probe`, `make libomega_gpu`,
  `make CC="gcc -fPIC" OUT_DIR=build-pic libomega_gpu`.
- Every step: `flock -o` on the shared lane CPU lock, then
  `bwrap --dev-bind / / --dev /dev --proc /proc -- taskset -c 10,11 nice -n 10`.
- Compilers: `734f0a39…` (`PIN`) and `2c824805…` (`FLOAT_PIN`, omega_torch kernels), sha256 in
  `part1/ENV`. Torch 2.14.0 in a separate Python 3.12.3 venv; MAX 26.7 venv for conformance.
- `runner/delta.sh` (part 1), `runner/delta2.sh` (part 2: cubin export and the dry-run rows that
  the missing cubins masked in part 1), `runner/crumbs.sh` (crumb state and a local trial merge).
- `SUMMARY` files list `step rc last-line`. In the logs the home directory prefix is replaced by
  `~` and, in `part2/cubin-compare.log`, the file owner by `<user>`. Nothing else is changed.

## Results

| Step | Exit | Result |
|---|---|---|
| #79 checker on `evidence/native-x86-be8c5130.json` | 1 | `PHYSICAL-RECEIPT REJECTED`, same lines as #79's committed log except the log directory path |
| #79 checker on `emulated-receipt.json` | 1 | REJECTED (40 failed; #79's committed log says 39, see finding F1) |
| #79 checker on `forged-receipt.json` | 1 | REJECTED, but for missing logs, not on the suite-log checks the control was written for (F1) |
| #79 checker on a missing receipt | 1 | REJECTED, `receipt is readable JSON` |
| #79 `tests/native/x86/test_mode_labels.py` | 0 | OK |
| #81 `tools/bootstrap.sh` | 0 | `bootstrap fixpoint RC=0` |
| #81 `OMEGA_OMC=2c82… python -m unittest -v pytorch/tests/test_omega_torch.py` | 0 | `Ran 22 tests`, `OK` |
| Control: same with the `734f…` compiler | 1 | `FAILED (errors=3)`, red as expected |
| #81 `py_compile` of `attach/torch/*.py` | 0 | |
| Control: `attach/torch/build.sh` with an archive lacking `omega_gpu_gemm_ex` | 1 | `FAIL … has no omega_gpu_gemm_ex`, red as expected |
| #81 `attach/torch/build.sh` with the real CUDApp `build-pic/libomega_gpu.a` | 0 | `BUILT`; `libcudapp_attach.so` sha256 `9ab55c77…`, the value #78 recorded |
| CUDApp inputs | 0 | `cubin_probe` `866cd603…`, `libomega_gpu.a` `18af54fd…`, PIC `9af8401a…` (`part1/inputs.sha256`), all equal to #78's records |
| Cubin export (CUDApp `build/artifact-export`, commands from the script header) | 0 | all 16 exported files byte-identical to #78's committed `evidence/device-window/L939-w3/cubins/` (`part2/cubin-compare.log`), matmul `1dac563e…`, GQA `90b5c752…` |
| #78 `run-device-window.sh --dry-run` before the export | 1 | `DRY-RUN INCOMPLETE`, the two window cubins `MISSING` (correct refusal) |
| #78 `run-device-window.sh --ledger AUDIT106 --dry-run` after the export | 0 | `DRY-RUN PASS: plan complete, no device opened`; no evidence directory created |
| Controls: no `--ledger` / `CUDA_VISIBLE_DEVICES=0` / unset / `--pairs 4` | 2 / 3 / 3 / 2 | each `REFUSE: …` |
| Controls: existing ledger `L939-w3` (dry-run) / torch lib absent / `PYTHON` without torch | 1 / 1 / 1 | `EXISTS`, `MISSING …absent.so`, `MISSING torch for PYTHON=/usr/bin/python3` |
| Control: existing ledger in device mode (`SPARK_WINDOW=NEGCTL-none`) | 2 | `REFUSE: … exists; evidence is never overwritten`, before any window call |
| #78 `conformance/run.sh` (CPU) | 0 | `CONFORMANCE HARNESS PASS`; device runs NOT_RUN |
| #78 `tools/bootstrap.sh`, `tools/test.sh` | 0, 0 | `bootstrap fixpoint RC=0`; `ALL SUITES RC=0` (397 cases) |
| `crumb verify .` at main, #78, #81, #82 | 0 | 12 crumbs current |
| `crumb verify .` at #79 | 1 | 3 of 12 STALE: `tests/native/x86`, `docs`, `.` (F2) |
| Local trial merge main + #78 + #79 + #81 + #82 | | conflicts only in the root `.crumb` (generated block) for #81 and #82; after `crumb compile .` 12 current (`part2/crumbs.log`) |

## Findings (agent triage; none is a security defect in shipped code)

- **F1, #79 (DRA-104), test integrity.** The checker's committed controls ran against log
  directories under a removed scratch path (`/dev/shm/…/rcpt`, `/dev/shm/…/forged`), and those logs and
  the synthetic accept fixture are not committed. From a clean clone, the forged receipt (EMULATED
  logs relabelled PHYSICAL) is rejected only because its logs are absent, so the suite-log checks
  it was written to exercise do not run. The accept path cannot be exercised at all. Every result is still
  REJECTED, the safe direction. Fix: commit the log directories under the names the checker
  derives (`<receipt>/` beside each `.json`) plus the synthetic fixture, clearly labelled
  not-evidence, and run all five controls from a test that `tools/test.sh` calls.
- **F2, #79, crumbs.** Head `6d5c0ddb` is crumb-STALE (3 of 12). It needs a `crumb compile .`
  commit before READY.
- **F3, merge order.** #78, #81 and #82 each recompiled the root `.crumb`, so whichever merges
  second or later conflicts there. Resolve by taking either side and committing `crumb compile .`
  (the trial merge shows 12 current afterwards). No source file conflicts.
- **F4, `AUDIT_SCOPE.md` gaps on main.** The scope did not list `pytorch/` (the Omega
  `torch.compile` backend and `pytorch/tests/test_omega_torch.py`), `attach/torch/` (CUDApp
  torch attachment, `build.sh` and its symbol gate), or
  `tests/native/test_freestanding_aggregate.py` (a CUDApp composition qualification script that
  only `docs/NATIVE-ABI.md` mentions). Fixed in this refresh of `AUDIT_SCOPE.md`; the aggregate
  script is listed with its prerequisites and is NOT_RUN here.

## NOT_RUN

- Any GB10 row (the device evidence is #78's windows `L939*`, window 3 `20261107T030848Z-b5d44f`
  at bridge `43ab4751`; `07f276fc` adds only docs, evidence and crumbs on top).
- `tests/native/test_freestanding_aggregate.py` (needs a CUDApp regalloc tree and core roots).
- The rest of the `d8174edd` rows: unchanged by these PRs. Their run is
  `evidence/audit/2026-11-06-d8174edd/`.
- Physical x86, hosted CI on any of these heads, and the outside review.
