# Device-window evidence directory control (CPU only)

`race.om` checks the evidence-directory step of `tools/run-device-window.sh`
(DRA-105, finding F5 of the DRA-106 audit refresh). Evidence is additions only:
a run under a ledger id that already has a directory must refuse, and two runs
started at the same moment with the same new ledger id must not both get past
that step. The script creates `evidence/device-window/<ledger>` with one
`mkdir` (no `-p`), which either creates the directory or fails, so exactly one
of two concurrent runs gets it.

Each trial, in a scratch tree holding a copy of the script:

1. Two device-mode runs with the same new ledger id start together (both block
   on one pipe until the driver writes to it). Pass: one exits 2 with a
   `REFUSE:` line, the other exits 1 without one.
2. The directory holds an empty `rc.txt`, a `window.txt` and no row log.
3. A third device-mode run on the same id exits 2 with `REFUSE:` and leaves
   `rc.txt` and `window.txt` the same size.
4. A dry-run on the same id prints `EXISTS` and exits 1.

No run reaches a window call. `SPARK_WINDOW=NEGCTL-none` skips the open,
`CUBIN_DIR` names a missing directory so the run that got the directory stops
at the cubin copy (exit 1) before the first row, and the runs get only
`PATH=/usr/bin:/bin`, where there is no `spark-window`. Opens no GPU and needs
no lease.

Compiler: omega-mv `e5b32567` `seed/out/omc`, sha256
`2c82480596bbdc50cda9626866209ef662d5834f278f839ff4ce0250c495029f`, the same
`OMEGA_SEEDED_OMC` that `tests/seeded_views.py` and the portable workflow pin.

```sh
printf '%s  %s\n' 2c82480596bbdc50cda9626866209ef662d5834f278f839ff4ce0250c495029f "$OMEGA_SEEDED_OMC" | sha256sum --check --strict
"$OMEGA_SEEDED_OMC" < tests/device-window/race.om > build/race && chmod +x build/race
build/race tools/run-device-window.sh build/race-scratch 100   # RACE PASS, exit 0
```

`SCRATCH` (here `build/race-scratch`) must not exist; remove it afterwards.
Usage errors exit 2.

Negative control: the script at `07f276fc` checked `[ ! -e "$out" ]` and then
ran `mkdir -p "$out"`. Both runs of a pair passed the check in 69 of 100
trials of the logged fresh-clone run on spark-b87b (97 of 100 in an earlier
working-tree run): `RACE FAIL`, exit 1. Its sequential and dry-run checks pass,
because they test the existing-directory case only. A mutant of the fix that
uses `mkdir -p` fails every trial, and its sequential check too. Log:
`evidence/device-window/race-F5.log`.
