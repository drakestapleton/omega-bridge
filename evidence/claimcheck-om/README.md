# Claims check port to seeded Omega (DRA-107)

`tools/claimcheck.sh` (shell, awk, sed) and its controls `tests/claimcheck.sh` are replaced by
`tools/claimcheck.om` (the whole check, seeded Omega) and `tests/claimcheck_test.om` (its gate).
Both are built by the seeded omc of omega-mv `e5b32567` (sha256 `2c824805…`); Portable CI runs
the gate and `build/claimcheck prep` on the real table.

| File | Content |
|---|---|
| `old-vs-new.tsv` | 83 table/argument runs and 16 judge streams, old shell vs new program: rc, stdout, stderr. Equal except the old dash `Illegal number` stderr noise (hugeline) and the usage wording. EXERCISED. |
| `gate-run.log` | `claimcheck cases=59 failures=0 RC=0`: 42 table cases, 16 judge streams, 1 judge mutant. |
| `negative-controls.log` | Wrong compiler → 65; a path-check mutant fails `gate-traversal-refused`; a judge mutant fails 5 cases. |
| `real-claims.log` | `evidence/release-v1/claims.tsv`: prep rc 0 (70 rows), tag rc 3 (G1-G4 open). |

Dropped from the shell version: the `OMEGA_SEED` selection and exit 65 for a wrong seed. The
bootstrap omc (`191b776e`) has no host words, so the check is built with the seeded omc instead.
The case tables in `tests/fixtures/claimcheck/cases` are the ones the shell controls generated
with sed at `0fbcf75a`, plus 12 edge cases.
