# Claims ledger: README.md, AGENTS.md, MISSION-REPORT.md at `d8174edd`

Issue: DRA-107 (W6 claims pass). Base: omega-bridge main
`d8174eddf953ad53e16f19eb5841459df99e24bb` (#74). Document lines below are the
lines on branch `hive/dra-107-claims-ledger` (base plus this pass's text fixes).

Revision 2 (2026-11-07, kanban card t_5fd2df46). Revision 1 checked only that
each cited path exists; most of its citations were line 1 of a source file.
This revision cites, for each claim, the line of a committed receipt (raw run
output) that supports it, or a source line where the claim is about what the
code does, and the machine-readable copy is
[`claims.tsv`](claims.tsv). `sh tools/claimcheck.sh prep` re-reads every cited
document and receipt line and requires the row's text in it byte for byte; the
decision is made by `tools/claimcheck.om` (seeded Omega, built with the
bootstrap seed `191b776e…`). Its controls are `tests/claimcheck.sh`, run by
`tools/test.sh`. Every row needs a document citation, SUPPORTED rows a receipt;
cited files must be regular files inside the repository; tag mode needs the
gate receipts G1-G4 below.

Status values: `SUPPORTED` (receipt line in this repository, checked), `FIXED`
(text was wrong against the repository or GitHub state; corrected on this
branch), `EXTERNAL` (evidence in another repository or on GitHub, recorded in
the notes), `NOT_RUN` (needs hardware or review; kept, not deleted),
`UNSUPPORTED` (no evidence; none remain).

The v1.0.0 tag and release notes stay gated: W3 DRA-104, W4 DRA-105 and W5
DRA-106 are not Done. Gates G1-G4 below are what `tools/claimcheck.sh tag`
requires.

## Findings of revision 2

1. README "Neither attachment has run a model on the GB10 yet" was false for
   ggml-omega, whose `evidence/gb10-model-20261029.json` (ggml-omega
   `a30322c9`) records a 16-step greedy CPU vs `OmegaGB10` comparison, verdict
   `EXERCISED_GREEDY_PASS`, on the outside model then resident. Fixed (R39).
2. The ggml test-backend-ops counts had no receipt link. The README now links
   the pinned receipt, ggml-omega `a30322c9`
   `evidence/gb10-20261027T0726Z/bo-gb10.tsv` (R37).
3. MISSION-REPORT "MAX/Omega numeric agreement" mixed two comparisons. Matmul:
   MAX and Omega host-wiring outputs have the same SHA-256 (`artifacts.sha256`
   lines 7-8). GQA: MAX against the fp64 oracle only, worst error 2.7e-7, a
   value stated only in the hand-written `evidence/MAX-INTEROP/5/RESULT.md`;
   no Omega GQA output was produced on CPU. The report now separates them
   (M6b, M6c; corrected after the reviewer's finding 5 on `d9583619`).
4. MISSION-REPORT "No PR exists" (revision 1: UNSUPPORTED) was checked on
   2026-11-07 with GitHub PR search in modular/modular by authors
   drakestapleton and aien-spark: none. The report now says no PR from this
   project was found by that search; EXTERNAL (M8). Revision 1 tied this row to
   "Drake decision 2"; decision 2 in DRA-100 is about GB10 rows, so that link
   was wrong.
5. The revision 1 status note in MISSION-REPORT asserted "Device rows remain
   NOT_RUN"; #78 (DRA-105) changes section 3, so the note now points at
   section 3 (M1).
6. `tools/test.sh` (the `ALL SUITES RC=0` acceptance command) runs only the
   baseline converter suites. The native-call, x86, seeded, freestanding,
   PyTorch and MAX claims are backed by their own committed receipts, cited
   below, not by that command. The release notes say which is which.
7. AGENTS.md does not yet list `tools/claimcheck.sh`/`claimcheck.om`; the
   instruction file is write-protected for this agent. Noted for the desk.
8. The reviewer profile's review of `d9583619` (MERGE_AFTER_FIX, 5 findings)
   found the checker could pass things it should refuse: an absolute
   `OMEGA_SEED` broke the test (hosted Portable run 42338394879), an
   unterminated last row was skipped, empty fields and rows without a
   document citation passed, gate paths were not contained in the repository,
   and M6b overstated the GQA comparison. All are fixed; `tests/claimcheck.sh`
   has a control for each (40 cases).
9. The re-review of `2a90893c` (MERGE_AFTER_FIX, 1 finding) showed one gate row
   with the id `G1 G2 G3 G4` satisfied all four required gates. Ids must now be
   one token, and the judge also requires each document record to be followed
   by the receipt record of the same id (non-blocking finding). 46 controls.

## Rows

| # | Document line | Receipt line (checked by `tools/claimcheck.sh`) | Status | Notes |
|---|---|---|---|---|
| R1 | `README.md:3` | `evidence/release-v1/fresh-clone-d8174edd-rehearsal.log:136` contains `cases=113 failures=0 RC=0` | SUPPORTED | Converter roles; fresh-clone differential suite at d8174edd. |
| R2 | `README.md:3` | `LICENSE:204` contains `---- LLVM Exceptions to the Apache 2.0 License ----` | SUPPORTED | License text; NOTICE carries the copyright line. |
| R3 | `README.md:5` | — | EXTERNAL | aien-architecture-mv#342 MERGED (gh, 2026-11-06). |
| R4 | `README.md:7` | — | FIXED | gh 2026-11-07: omega-bridge #23 MERGED 4f231fa9, #30 MERGED 2eb3ffc0; ggml-omega #1 MERGED fbaf2ec1, #2 MERGED 0ab63fe8. |
| R5 | `README.md:8` | — | EXTERNAL | omega-mv#870, #871 OPEN (gh). |
| R6 | `README.md:9` | `conformance/build.sh:9` contains `omega_runner.c "$cudapp/build/libomega_gpu.a"` | SUPPORTED |  |
| R6b | `README.md:9` | `tools/run-device-window.sh:30` contains `spark-window run "$cudapp/build/cubin_probe"` | SUPPORTED |  |
| R7 | `README.md:11` | `tools/bootstrap.sh:5` contains `bootstrap requires Linux AArch64` | SUPPORTED |  |
| R8 | `README.md:11` | — | NOT_RUN |  |
| R9 | `README.md:15` | `tools/bridge:10` contains `191b776ef98821597c3e30655da6d680a9b66edbc9ceaca3c39c61ea6df098e9` | SUPPORTED |  |
| R10 | `README.md:17` | `evidence/01-recovered-red.log:21` contains `cases=20 failures=8 RC=1` | SUPPORTED |  |
| R11 | `README.md:17` | `docs/WALKTHROUGH.md:157` contains ``rc=24`` | SUPPORTED |  |
| R12 | `README.md:27` | `tools/bootstrap.sh:6` contains `pin=29b12760f4c962606411d6bf25032aedef063301` | SUPPORTED |  |
| R13 | `README.md:29` | `.github/workflows/portable.yml:2` contains `name: Portable bridge behavior` | SUPPORTED | Workflow definition. Hosted runs at d8174edd: CI 42233587949 success, Portable bridge behavior 42233588122 success (gh run list, 2026-11-07); run logs are on GitHub, not committed. |
| R14 | `README.md:35` | — | EXTERNAL | CUDApp workflow; not in this repository. |
| R15 | `README.md:43` | `evidence/freest-fixed-view-regression/freest-host.log:4` contains `PASS literal-count shifts: seed/native-C parity and wrong-direction negative control` | SUPPORTED | Receipt from the fixed-view regression run (host); the same line is in evidence/audit/2026-11-05-2954d46/logs/freest+seeded.log. |
| R16 | `README.md:49` | `evidence/release-v1/fresh-clone-d8174edd-rehearsal.log:25` contains `PASS fib` | SUPPORTED |  |
| R17 | `README.md:61` | `evidence/release-v1/fresh-clone-d8174edd-rehearsal.log:190` contains `attachment cases=2 failures=0 RC=0` | SUPPORTED |  |
| R18 | `README.md:64` | `evidence/typed-views-seeded-device-free.log:1` contains `SEEDED CONVERTER differential C/Python/native/x86 and pin/arithmetic/ABI controls PASS` | SUPPORTED |  |
| R19 | `README.md:64` | `evidence/typed-views-native-float-e5.log:10` contains `NATIVE-FLOAT PASS` | SUPPORTED |  |
| R20 | `README.md:66` | `evidence/omega-torch-m1/tests-m1.log:25` contains `Ran 22 tests` | SUPPORTED | 22 tests OK on CPU (tests-m1.log:27 OK). |
| R20b | `README.md:66` | `evidence/omega-torch-m1/timings-low.json:58` contains `"omega_ns": [` | FIXED | WolframLanguageEvaluator on the 30 eager_ns/omega_ns pairs of timings-low.json: Median[o/e] = 65.8629606673294 (min 39.88, max 94.60). Re-checked in this pass. |
| R21 | `README.md:68` | `docs/DEEPINFER.md:1` contains `# DeepInfer as a bridge target` | SUPPORTED | Proposal document; the claim is that it is proposed, nothing more. |
| R22 | `README.md:76` | `evidence/native-call-v1/run.log:14` contains `NATIVE-CALL PASS (not run: none)` | SUPPORTED |  |
| R23 | `README.md:78` | `evidence/deepinfer-flops-pairs/run.log:6` contains `PASS C++ grid (upstream = Omega = enumeration)` | SUPPORTED |  |
| R24 | `README.md:80` | `evidence/typed-views-native-kinds.log:2` contains `PASS fsum f32 lanes == C oracle` | SUPPORTED |  |
| R25 | `README.md:82` | `evidence/native-v2-compiler-profile/split-v2.log:84` contains `host=fclose,fopen,fstat,stat,getuid,geteuid,getgid,getegid,lstat` | SUPPORTED | Receipt names the nine host words. The device and clock word counts are the docs/NATIVE-ABI.md contract; the device suite verdict is R25c. |
| R25b | `README.md:82` | `evidence/native-x86-aien-abi1/v2-final.log:132` contains `NATIVE-CONTEXT PASS capacity4098` | SUPPORTED |  |
| R25c | `README.md:82` | `evidence/native-x86-aien-abi1/v2-final.log:165` contains `NATIVE-DEVICE-QUAL PASS (15 word controls, 2 ABI controls, 5 ioctl controls` | SUPPORTED | AArch64 v2 device qualification line from the aien-abi1 run (chip NOT_RUN). |
| R26 | `README.md:82` | — | FIXED | git merge-base --is-ancestor 5b1fd722 d8174edd: true. |
| R27 | `README.md:82` | — | NOT_RUN |  |
| R28 | `README.md:84` | `evidence/native-x86-aien-abi1/v2-final.log:165` contains `5 ioctl controls` | SUPPORTED |  |
| R29 | `README.md:87` | — | FIXED | git merge-base --is-ancestor 249df29 d8174edd: true. |
| R30 | `README.md:90` | `tools/native:52` contains `X86_PIN=be8c51301307555254fc59e351d281aae1aa096d91521777e33a41c8b446448a` | SUPPORTED |  |
| R31 | `README.md:104` | `evidence/native-x86-hosted/qualification.log:483` contains `PASS freestanding x86 epoch/MAX trap, nested and signed trap, four threads EMULATED` | SUPPORTED | x86 freestanding objects and callers, EMULATED (qemu); hosted x86 qualification run of #68. |
| R32 | `README.md:111` | `docs/NATIVE-ABI.md:110` contains ``/proc/self/maps` paths under QEMU 8.2.2` | SUPPORTED | Document-to-document: the QEMU 8.2.2 observation is recorded in docs/NATIVE-ABI.md; raw tool versions in evidence/portable-freest-host.log:65. |
| R33 | `README.md:113` | `evidence/native-x86-be8c5130-controls.log:316` contains `NATIVE-X86 EMULATED PASS (six languages built and run; native x86 NOT_RUN)` | SUPPORTED |  |
| R33b | `README.md:112` | `evidence/native-x86-be8c5130-controls.log:262` contains `PASS mismatched x86 compiler refuses before creating outputs` | SUPPORTED |  |
| R34 | `README.md:115` | — | NOT_RUN |  |
| R35 | `README.md:120` | `src/kernel_leaf.om:1` contains `not a loader or code validator` | SUPPORTED | Source claim (what the file emits and what it is not); no run is claimed. |
| R36 | `README.md:137` | — | FIXED | gh: ggml-omega #1, #2 MERGED. |
| R37 | `README.md:137` | — | EXTERNAL | Receipt pinned in README: ggml-omega a30322c9 evidence/gb10-20261027T0726Z/bo-gb10.tsv lines 2, 3, 6 (MUL_MAT 871/0, RMS_NORM 7/0, SWIGLU 12/0, verdict PASS). Re-read in this pass. |
| R38 | `README.md:138` | `evidence/attach-gb10-20261027T0726Z/torch.log:15` contains `torch rc=0` | SUPPORTED | torch.log lines 1-13 are the 12 cases plus the mutant; line 14 PASS. |
| R39 | `README.md:140` | — | FIXED | FIXED in this pass. Old text "Neither attachment has run a model on the GB10 yet" was false for ggml-omega: its evidence/gb10-model-20261029.json (a30322c9) records verdict EXERCISED_GREEDY_PASS, 16 steps, top1_agree 16, CPU vs OmegaGB10, on the outside model then resident. New text states that and that it is not a qualification. |
| R40 | `README.md:146` | — | EXTERNAL | External DOI. |
| A1 | `AGENTS.md:3` | `evidence/native-x86-be8c5130.json:5` contains `"native_x86": "NOT_RUN"` | SUPPORTED | The emulated receipt records native_x86 NOT_RUN. |
| A2 | `AGENTS.md:13` | `tools/bridge-freest:1` contains `#!/` | FIXED | tools/bridge-freest exists; tools/bridge-seeded is R18. |
| A4 | `AGENTS.md:30` | `evidence/release-v1/fresh-clone-d8174edd-rehearsal.log:13` contains `bootstrap fixpoint RC=0` | SUPPORTED |  |
| A5 | `AGENTS.md:36` | `tools/native:51` contains `PIN=734f0a39319fbfa930bcc62cb30dbf06d47d78e126372b74f5baf478e6126b61` | SUPPORTED |  |
| A6 | `AGENTS.md:38` | `evidence/native-v2-compiler-profile/README.md:22` contains `c000ec029fb85847084a82e345cb7b384cc678a735ed37e9fcbc0f557534b911` | SUPPORTED |  |
| A6b | `AGENTS.md:38` | `evidence/native-v2-compiler-profile/README.md:21` contains `078200466af2dc0452da7793b186d91bc9539f0cf5fafa15bcdb2a48e3bedef7` | SUPPORTED |  |
| A7 | `AGENTS.md:39` | `docs/NATIVE-ABI.md:876` contains `b8f8f1371bc0303f8da02db8b754e085d5dd852620c8d8d676c5769c233d9195` | SUPPORTED |  |
| A8 | `AGENTS.md:40` | `evidence/native-x86-be8c5130.json:11` contains `"x86_omc_sha256": "be8c51301307555254fc59e351d281aae1aa096d91521777e33a41c8b446448a"` | SUPPORTED |  |
| A10 | `AGENTS.md:44` | `tools/bridge-seeded:21` contains `2c82480596bbdc50cda9626866209ef662d5834f278f839ff4ce0250c495029f` | SUPPORTED |  |
| A11 | `AGENTS.md:79` | `evidence/release-v1/fresh-clone-d8174edd-rehearsal.log:200` contains `ALL SUITES RC=0` | SUPPORTED |  |
| A12 | `AGENTS.md:79` | `evidence/native-call-v1/run.log:3` contains `PASS c-bti caller` | SUPPORTED |  |
| A13 | `AGENTS.md:81` | — | NOT_RUN | Device commands need a GB10 window; the window evidence is DRA-105 (#78), gate G2. |
| A14 | `AGENTS.md:105` | `evidence/native-abi-v2/v2-run.log:3` contains `ABI v1 bindings byte-identical` | FIXED | docs/NATIVE-ABI.md documents v1 and v2; v2 run receipt. |
| M1 | `MISSION-REPORT.md:7` | — | FIXED | Dated-snapshot note; changed in this pass to point at section 3 for device rows instead of asserting NOT_RUN (section 3 changes when #78 lands). |
| M2 | `MISSION-REPORT.md:24` | `tools/build.sh:5` contains `want=191b776ef98821597c3e30655da6d680a9b66edbc9ceaca3c39c61ea6df098e9` | SUPPORTED |  |
| M3 | `MISSION-REPORT.md:31` | — | EXTERNAL | omega/ and cudapp/ evidence lives in omega-mv and CUDApp. |
| M4 | `MISSION-REPORT.md:37` | `evidence/MAX-INTEROP/3/tests.log:1` contains `SUMMARY {"checks": 49, "fail": 0}` | SUPPORTED |  |
| M5 | `MISSION-REPORT.md:39` | `docs/max/MAX-26.7-FEASIBILITY.md:9` contains `Pinned ref: tag `max/v26.7.0`` | SUPPORTED | MAX 26.7 analysis copied into docs/max/ (pin max/v26.7.0). |
| M6 | `MISSION-REPORT.md:40` | `evidence/MAX-INTEROP/5/harness.log:10` contains `CONFORMANCE HARNESS PASS` | SUPPORTED | harness.log line 10: CONFORMANCE HARNESS PASS (CPU only; DEVICE RUNS NOT_RUN at line 9). |
| M6b | `MISSION-REPORT.md:41` | `evidence/MAX-INTEROP/5/artifacts.sha256:8` contains `60a7f7d46597cfff1cd126df12aa8583f191fc6c64a2a608341608f2de8e70a4  conformance/build/omega-matmul-v1.bin` | SUPPORTED | FIXED wording after review. Matmul equality is the matching hashes of the MAX and Omega host-wiring outputs (artifacts.sha256 lines 7-8, 60a7f7d4...); conformance/verify.py checks each output against its own checksum and the oracle, not one against the other. |
| M6c | `MISSION-REPORT.md:41` | `evidence/MAX-INTEROP/5/RESULT.md:16` contains `MAX causal GQA matches the fp64 oracle; worst absolute error `2.7e-7`` | SUPPORTED | GQA is MAX against the fp64 oracle only (RESULT.md:16, hand-written summary; harness.log has the checks and PASS verdict, not the value). No Omega GQA output was produced on CPU (harness.log line 8 is Omega matmul only). |
| M7 | `MISSION-REPORT.md:59` | — | NOT_RUN | At d8174edd every GB10 row is NOT_RUN. #78 (DRA-105) adds window evidence (window 3: 10/10 rows rc 0); this row changes when #78 merges. |
| M8 | `MISSION-REPORT.md:75` | — | EXTERNAL | Was UNSUPPORTED. Checked 2026-11-07: gh search prs --repo modular/modular --author drakestapleton and --author aien-spark return none. The report now says no PR from this project was found by that search (narrowed after review). |
| M9 | `MISSION-REPORT.md:80` | — | EXTERNAL | Correction carried from #28; the thread itself is private. |
| M10 | `MISSION-REPORT.md:101` | — | NOT_RUN | Residual-risk statements, not runs. |

## Pending on open pull requests (re-run this pass on the release-candidate head)

| PR | Issue | Rows that change when it merges |
|---|---|---|
| #78 `07f276fc` | DRA-105 | M7: MISSION-REPORT §3a records window 3 (`20261107T030848Z-b5d44f`) 10/10 rows rc 0; cite `evidence/device-window/L939-w3/` rows. A13 and R27 stay NOT_RUN for chip qualification. Gate G2 closes. |
| #81 `d9791209` | DRA-103 | R20/R20b gain `evidence/attach-torch-cpu-d8174ed/` and `evidence/omega-torch-m1/tests-main-d8174ed.log`; gate G4 closes. |
| #82 `bc7d3404` | DRA-106 | AUDIT_SCOPE.md only; R8 stays NOT_RUN until the outside review report is committed or linked (gate G3). |
| #79 `6d5c0ddb` (fix in kanban t_17fa5725) | DRA-104 | Checker only; R34 and A1 stay NOT_RUN/EMULATED until `evidence/native-x86-physical-be8c5130.json` is committed (gate G1) and README/AGENTS.md flip "physical x86 NOT_RUN". |

Every merge shifts document lines. After the last merge, update the line
numbers and texts in `claims.tsv` and this table, then run
`sh tools/claimcheck.sh tag` on the release-candidate head.

## Release gates

| Gate | Issue | Receipt that must exist at the tag |
|---|---|---|
| G1 | DRA-104 | `evidence/native-x86-physical-be8c5130.json` (+ logs), accepted by `tests/native/x86/check_physical_receipt.py` (#79) |
| G2 | DRA-105 | `evidence/device-window/README.md` and its `L939*` windows (#78) |
| G3 | DRA-106 | `evidence/release-v1/independent-review.md`: the outside reviewer's report (committed or linked) and each finding's disposition (name proposed here) |
| G4 | DRA-103 | `evidence/attach-torch-cpu-d8174ed/README.md` (#81) |

## Revision 1 path check (kept for history)

```sh
grep '^| [RAM][0-9]' evidence/release-v1/claims-ledger-d8174edd.md \
  | grep -o '`[a-zA-Z][^` ]*/[^` ]*`' \
  | tr -d '`' | sed 's/:[0-9]*$//' | grep -v '^omega/\|^cudapp/' | sort -u \
  | while read p; do git cat-file -e d8174edd:"${p%/}" 2>/dev/null || echo "MISSING $p"; done
```

Revision 1 result at `d8174edd`: no `MISSING` lines, with the planted-row
negative control in `ledger-check-negative-control.log`. Superseded by
`tools/claimcheck.sh`, which also checks the line and its text.
