# Audit refresh, 2026-11-07: the open PR heads on top of candidate d8174edd

`AUDIT_SCOPE.md` names `d8174eddf953ad53e16f19eb5841459df99e24bb` as the candidate, and `main` is
still that commit. Three open PRs change what a reviewer has to read and run. This directory
holds a fresh-clone run of the commands those PRs add or change, each at the PR's exact head:

| PR | Head | Issue | What it adds to the review |
|---|---|---|---|
| #78 | `07f276fc80c85217cf6c266b35527b2e13906081` | DRA-105 | `tools/run-device-window.sh` (one exclusive lease, closes by id, refuses an existing evidence directory; that check is not atomic, see F5), `conformance/max_runner.py` (GPU inputs moved to the device), GB10 evidence `evidence/device-window/L939*` |
| #79 | `6d5c0ddbf39c54346d33d1c7eb19ee9458621e6f` | DRA-104 | `tests/native/x86/check_physical_receipt.py`, `docs/NATIVE-X86-PHYSICAL.md` |
| #81 | `d9791209a3c0b4b6893a7bcdd6ab9d761e232182` | DRA-103 | `docs/OMEGA-TORCH.md` (66x slowdown stated), CPU recheck evidence; no code change |

After this run, #79 moved to `882e3c061723205fbaf34c8a949e1be3451ac9e7`: the Python checker is
replaced by the seeded-Omega `tests/native/x86/check_physical_receipt.om` and its gate
`check_receipt_test.om` (run by Portable CI). The #79 rows below audit `6d5c0ddb` only; a reviewer
of `882e3c06` reruns that gate instead of `check_physical_receipt.py`.

Status: EXERCISED on one Linux AArch64 host (spark-b87b). This is not the independent review.
Agent reviews, including the `reviewer` profile verdict linked from DRA-106, do not count as the
outside review, and the outside reviewer is Drake's choice (decision 3). No GPU was opened: every step ran with
`CUDA_VISIBLE_DEVICES=` (empty), and `spark-window status` reported `no window open` before and
after parts 1 and 2 (part 3 only reads files and clones). The GB10 rows themselves are #78's committed window evidence, not re-run here.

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
  the missing cubins masked in part 1), `runner/crumbs.sh` (crumb state and a local trial merge),
  `runner/delta3.sh` (part 3, added after the `reviewer` profile's MERGE_AFTER_FIX on `400be39e`:
  strict cubin comparison with negative controls, and the trial merge repeated at `400be39e`).
- The `runner/` scripts are historical receipts: the exact shell that produced these logs, kept
  byte-for-byte so the logs can be traced. They are not part of the product, CI or any gate, and
  must not be rerun as a check. A repeat audit is run from `AUDIT_SCOPE.md`, whose gates are the
  repository's seeded-Omega programs.
- Part 2's `cubin-compare` row is not a check. `delta2.sh` printed `DIFF`/`NOCOMMITTED` lines
  but recorded `rc=0` unconditionally, and it did not compare the two file sets or the count. Its
  log and runner stay as they ran. Part 3's `cubin-compare` replaces it: rc 0 only when both
  sets hold the same 16 names and every file is byte-identical, and its missing-file,
  changed-file and extra-file controls each exit 1.
- `SUMMARY` files list `step rc last-line`. In the logs the home directory prefix is replaced by
  `~` and, in `part2/cubin-compare.log`, the file owner by `<user>`. Nothing else is changed.

## Results

| Step | Exit | Result |
|---|---|---|
| #79 checker on `evidence/native-x86-be8c5130.json` | 1 | `PHYSICAL-RECEIPT REJECTED`, same lines as #79's committed log except the log directory path |
| #79 checker on `emulated-receipt.json` | 1 | REJECTED (40 failed; #79's committed log says 39, see finding F1) |
| #79 checker on `forged-receipt.json` | 1 | REJECTED for its file name and absent logs; the suite-log rejection it was written for is not exercised (F1) |
| #79 checker on a missing receipt | 1 | REJECTED, `receipt is readable JSON` |
| #79 `tests/native/x86/test_mode_labels.py` | 0 | OK |
| #81 `tools/bootstrap.sh` | 0 | `bootstrap fixpoint RC=0` |
| #81 `OMEGA_OMC=2c82… python -m unittest -v pytorch/tests/test_omega_torch.py` | 0 | `Ran 22 tests`, `OK` |
| Control: same with the `734f…` compiler | 1 | `FAILED (errors=3)`, red as expected |
| #81 `py_compile` of `attach/torch/*.py` | 0 | |
| Control: `attach/torch/build.sh` with an archive lacking `omega_gpu_gemm_ex` | 1 | `FAIL … has no omega_gpu_gemm_ex`, red as expected |
| #81 `attach/torch/build.sh` with the real CUDApp `build-pic/libomega_gpu.a` | 0 | `BUILT`; `libcudapp_attach.so` sha256 `9ab55c77…`, the value #78 recorded |
| CUDApp inputs | 0 | `cubin_probe` `866cd603…`, `libomega_gpu.a` `18af54fd…`, PIC `9af8401a…` (`part1/inputs.sha256`), all equal to #78's records |
| Cubin export (CUDApp `build/artifact-export`, commands from the script header) | 0 | 16 files: 2 `.cubin` and 14 sidecars (manifest, json, sha256, cbank, qmd, text). Part 3 `cubin-compare.log`: same 16 names and every file byte-identical to #78's committed `evidence/device-window/L939-w3/cubins/`, matmul `1dac563e…`, GQA `90b5c752…` |
| Controls: a file removed, one byte appended to the matmul cubin, an extra file | 1 / 1 / 1 | `CUBIN-COMPARE FAIL` each (part 3) |
| #78 `run-device-window.sh --dry-run` before the export | 1 | `DRY-RUN INCOMPLETE`, the two window cubins `MISSING` (correct refusal) |
| #78 `run-device-window.sh --ledger AUDIT106 --dry-run` after the export | 0 | `DRY-RUN PASS: plan complete, no device opened`; no evidence directory created |
| Controls: no `--ledger` / `CUDA_VISIBLE_DEVICES=0` / unset / `--pairs 4` | 2 / 3 / 3 / 2 | each `REFUSE: …` |
| Controls: existing ledger `L939-w3` (dry-run) / torch lib absent / `PYTHON` without torch | 1 / 1 / 1 | `EXISTS`, `MISSING …absent.so`, `MISSING torch for PYTHON=/usr/bin/python3` |
| Control: existing ledger in device mode (`SPARK_WINDOW=NEGCTL-none`) | 2 | `REFUSE: … exists; evidence is never overwritten`, before any window call |
| #78 `conformance/run.sh` (CPU) | 0 | `CONFORMANCE HARNESS PASS`; device runs NOT_RUN |
| #78 `tools/bootstrap.sh`, `tools/test.sh` | 0, 0 | `bootstrap fixpoint RC=0`; `ALL SUITES RC=0` (397 cases) |
| `crumb verify .` at main, #78, #81, #82 (`f2e2f449`) | 0 | 12 crumbs current |
| `crumb verify .` at #79 | 1 | 3 of 12 STALE: `tests/native/x86`, `docs`, `.` (F2) |
| Local trial merge main + #78 + #79 + #81 + #82 | | Part 2 merged #82 at `f2e2f449`, the pre-refresh head. Part 3 merged it at the reviewed head `400be39e`. In both, only the root `.crumb` (generated block) conflicts, at #81 and at #82, and after `crumb compile .` all 12 are current. Later #82 heads add docs, evidence and the root crumb only, so the desk still recompiles after merging. |

## Findings (agent triage; none is a security defect in shipped code)

- **F1, #79 (DRA-104), test integrity.** The checker's committed controls ran against log
  directories under a removed scratch path (`/dev/shm/…/rcpt`, `/dev/shm/…/forged`), and those
  logs and the synthetic accept fixture are not committed. From a clean clone, the forged receipt
  (EMULATED logs relabelled PHYSICAL) is rejected for its file name (no `native-x86-physical-<pin8>`
  prefix) and for absent logs, and its suite-content checks run on missing content. The control it
  was written to be (suite-log checks refusing real EMULATED logs under a PHYSICAL label) is
  therefore not exercised. The accept path cannot be exercised at all. Every result is still
  REJECTED, the safe direction. Fix: stage each fixture under the checker's required receipt
  basename (`native-x86-physical-<pin8>.json`, in its own directory) with its four logs in the
  derived `native-x86-physical-<pin8>/` directory beside it. Commit the synthetic fixture too,
  labelled not-evidence, and run all controls from a test that `tools/test.sh` calls.
- **F2, #79, crumbs.** Head `6d5c0ddb` is crumb-STALE (3 of 12). It needs a `crumb compile .`
  commit before READY.
- **F3, merge order.** #78, #81 and #82 each recompiled the root `.crumb`, so whichever merges
  second or later conflicts there. Resolve by taking either side and committing `crumb compile .`
  (both trial merges show 12 current afterwards). No source file conflicts.
- **F5, #78 (DRA-105), evidence directory race.** `tools/run-device-window.sh` checks
  `[ ! -e "$out" ]`, then runs `mkdir -p "$out"` and truncates `rc.txt`. Two concurrent runs with
  the same new ledger id can both pass the check and mix their output. [INFERENCE: not
  reproduced.] Fix in #78: create the directory with a plain `mkdir` that fails if it already
  exists, and add a concurrent-invocation control. Sequential reuse of an id is refused today
  (control above, exit 2).
- **F6, this packet (from the `reviewer` profile).** `AUDIT_SCOPE.md` had three problems, all fixed
  in the head after `400be39e`:
  - It put the device commands under the `bwrap --dev /dev` wrapper, which hides the GPU.
  - The PyTorch command lacked `CUDA_VISIBLE_DEVICES=`.
  - The next-profile float invocation was missing.

  The framework trust boundaries (cache, `OMEGA_OMC`, `CUDAPP_TORCH_LIB`, the single-symbol gate)
  are now named under "Trust boundaries".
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
