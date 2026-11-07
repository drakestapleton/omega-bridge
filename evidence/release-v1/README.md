# evidence/release-v1: claims pass and v1.0.0 tag preparation (DRA-107)

| File | What it is |
|---|---|
| `claims.tsv` | One row per claim in README.md, AGENTS.md and MISSION-REPORT.md: document line, receipt line, the text each must contain, status. Gate rows G1-G4. Input of `tools/claimcheck.om` (seeded Omega; replaced `tools/claimcheck.sh`). |
| `claims-ledger-d8174edd.md` | The same rows for people, with notes and the findings of each revision. |
| `RELEASE-NOTES-v1.0.0.draft.md` | Draft release notes: evidence per claim. DRAFT until the tag. |
| `fresh-clone-d8174edd-rehearsal.log` | Revision 1 pre-tag rehearsal at main `d8174edd` (`ALL SUITES RC=0`). |
| `fresh-clone-claims-r2-rehearsal.log` | Revision 2 rehearsal at `3c2d599f` (before the review fixes): bootstrap, build, test (including `tests/claimcheck.sh`) and `tools/claimcheck.sh prep`. |
| `fresh-clone-claims-r2-after-review-rehearsal.log` | The same at `e0e7a68a`, after the reviewer's findings on `d9583619` were fixed. |
| `fresh-clone-claims-r2-review2-rehearsal.log` | The same at `cf1ef566`, after the re-review finding on `2a90893c` was fixed (46 controls). |
| `claimcheck-prep.log`, `claimcheck-tag.log`, `claimcheck-negative-controls.log` | Revision 2 claims check before the review: prep PASS, tag refused (gates open), and planted failures. |
| `claimcheck-*-after-review.log` | The same after the review fixes (70 rows). |
| `ledger-check-negative-control.log` | Revision 1 path-check control (history). |

None of these files is a tag, a release or hardware evidence.

## Tag runbook (for the desk; do not run before DRA-104, DRA-105 and DRA-106 are Done)

1. Desk merges #78, #81, #82, #79 (after kanban t_17fa5725) and this branch,
   each with a signed `reviewer` verdict and a `crumb compile .` where the root
   crumb conflicts. The physical x86 receipt (G1) and the outside review record
   (G3) are committed by their owners.
2. On the release-candidate head, update the line numbers and texts in
   `claims.tsv` (every merge shifts document lines), re-check each row's
   receipt, and rename the ledger to the head (`claims-ledger-<sha8>.md`).
3. From a fresh clone of that head on Linux AArch64:
   `tools/bootstrap.sh && tools/build.sh && tools/test.sh` must end
   `ALL SUITES RC=0`; `build/claimcheck tag` (built with `"$OMEGA_SEEDED_OMC" < tools/claimcheck.om > build/claimcheck && chmod +x build/claimcheck`) must exit 0 and print
   `TAG-READY yes`.
4. The desk tags that exact head (annotated, signed if the key ceremony allows),
   `git tag -a v1.0.0 <sha>`, and publishes the release notes with the `DRAFT`
   status line removed.
5. From a fresh clone of the tag, repeat step 3 and commit the log as
   `evidence/release-v1/fresh-clone-v1.0.0.log` on main (DRA-107 evidence path).
   A commit cannot contain the log of a clone of itself, so this is a follow-up
   commit.
