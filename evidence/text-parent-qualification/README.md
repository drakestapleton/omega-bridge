# L555 parent qualification of L551 text conversion

Bay 2, kanban t_93b414c3 (run 343), 2026-11-09, host spark-b87b, CPU only under queen pool locks.
Instruments here are test-only Python and shell; conversion lives in `src/toc.om`.

## What was qualified

- Immutable L551 source: `e9511dbde3530089ace29d6ad1b5176a2c4ed2b2` (L551 patch tip 81488ae3 plus the
  bay 10 AUDIT_SCOPE desk fix; `src/toc.om` blob 56e4b8b7, sha256 43feb9e9…4bf4a, emitter `build/bridge`
  ca6c697b…7eed3c). Results: `results-e9511dbd/`.
- Fixed head after the whole-core review: `0661eb6c3db3c35bfbc8be9a83f23b920c418d42` (toc.om 76fb3828…209c8a,
  emitter 3b2756f5…676a2f). Results: `results-0661eb6/`.
- Pins (both runs): seed `build/bootstrap/omc` 191b776e…df098e9 (bootstrap fixpoint from Omega 29b12760),
  seeded omc 2c824805…9029f, draft-1049 next compiler d89bdc08…aeec built from omega-mv 7e93ca8e
  (`seed/omc/omc.om` 0a0f4bbc…0549). Home prefixes in copied receipts are shown as `~`.

## Gates (`gate.sh HEAD EVIDENCE_DIR`)

| Gate | e9511dbd | 0661eb6 |
|---|---|---|
| Independent probe `probe.py` (all 256 bytes raw + escaped, 17 frozen oracle cases, 60 random multi-text programs, pool/table/bounds, refusals via wrapper and direct, byte-mutation fuzz, every prefix, C ASan+UBSan and -O2, Python, library view/edit callers, `nm` read-only storage) | 1152/1152, library PASS | 1165/1165, library PASS |
| Emitter mutants, each built by the seed from a mutated toc.om | 10/10 caught | 13/13 caught |
| Clean-clone replay: bootstrap + `tools/test.sh` | ALL SUITES RC=0, text 760/760, direct 20/20, controls 16/16 | ALL SUITES RC=0, text 760/760, direct 50/50, controls 16/16; replay emitter 3b2756f5 = work clone |
| Seeded suites seeded, seeded_float, seeded_views, seeded_runtime_views, freest_views, freest, seeded_next | not valid (see below) | all PASS (SEEDED-NEXT PASS) |
| cabi gate | not valid | OMEGA-BRIDGE CABI GATE PASS |
| Emitter delta vs e9511dbd (`emitdiff.py`, 177 committed sources x 14 mode bytes) | n/a | 2455 identical, 23 changed, all refusal-code changes (seeded modes, text line now 24), 0 accepted programs changed |

Run 1 (e9511dbd) seeded suites and cabi gate are void: `src/toc.om` was edited in the work clone
while the run was in progress, so `tools/bridge` refused with "rebuild required". Its probe,
mutants and clean-clone replay ran before the edit or in a separate clone and stand. The run 2
`emitdiff` step first failed on a predicate bug in the instrument (refusal-code changes were
counted as failures); `emitdiff-rerun` in `steps.txt` is the corrected run on the same binaries.

## Whole-core review and fixes

A fresh-context reviewer read all 7,135 lines of `src/toc.om` at e9511dbd: APPROVE_WITH_FIXES.

| Finding | Before (seed / build/bridge) | Fix in d5b88e7 / 0661eb6 |
|---|---|---|
| F1 duplicate text/global/fn names | 10 / 0 | 10 (walk_sig, parse_global, parse_tx) |
| F2 literal index into an empty text | 21 / 0 | 21; also `put g 4 1` on a global array (21 / 0 before) |
| F3 words after a global's count | 5 / 0 | 16 |
| F4 text or global name over 8 bytes | 13 / 0 | 13 |
| F5 CAPABILITIES capacity numbers | doc 65,536 / 262,144 | doc 1,048,576 / 4,194,304 (code values) |
| F6 seeded-mode text line with a raw byte below 32 | 16 (documented 24) | 24 before tokenizing |
| F7 `o_io` const cast on the read branch | unreachable: every read target passes `writable` (20) | none, recorded |
| F4c fn names of 9 to 63 bytes | seed 0 / converter 13 | none: fail-closed and documented as eight-character names |

The delta review of d5b88e7 by the same reviewer returned APPROVE (no seed-accepted unit newly
refused, token stream aligned); its two suggested test rows were added in 0661eb6.

Not run: GPU or device, `tests/native` (reads neither `src/toc.om` nor `build/bridge`), merge.
No universal or runtime-retirement claim.
