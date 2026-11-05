# AUDIT_SCOPE.md clean-clone run, 2026-11-05, revision 2954d46

Every command in `AUDIT_SCOPE.md` "Run every test" was run from a fresh clone of
`2954d46866f9867dea6d62853f68273773f01805` (main `4ad48c45` plus the conformance CPU-run fix) on
one Linux AArch64 host (DGX Spark, `uname` in `env.txt`). Status: EXERCISED on that host. Device
steps are NOT_RUN: no GPU window was authorized for this refresh.

## Files

- `rc.tsv`: one row per step: name, exit code, wall seconds, the environment passed, the command.
- `logs/<step>.log`: combined stdout and stderr of each step.
- `run.log`: start and end times; `env.txt`: tool versions, compiler and QEMU sha256s, and the
  CUDApp and omega-mv revisions used.
- `runner/audit-runs.sh`, `runner/audit-runs-freest.sh`: the scripts that produced the files;
  `runner/qemu-x86-L` execs `qemu-x86_64 -L /usr/x86_64-linux-gnu`.

## How the steps ran

- Each step runs under `env -i` with only `HOME`, `PATH` (Zig 0.13.0, Go 1.27.3, `~/.cargo/bin`,
  `/usr/local/bin:/usr/bin:/bin`), `GOCACHE`, `LANG` and the variables listed in its `rc.tsv` row,
  so a variable the document does not name is not inherited from the shell.
- Light steps ran at `nice 19` on cores 0-4 and 15-19. The MAX steps (`conformance`, `max-cpu`)
  ran on cores 5-9 behind the host's heavy-job lock with at least 20 GiB available.
- Rows without a suffix use the command exactly as the previous `AUDIT_SCOPE.md` printed it.
  Rows with a `+` suffix add the variables that command also needs; the refreshed document
  prints those variables.

## Rows that exit nonzero, and why

| Step | Exit | Cause |
|---|---|---|
| `v2` | 2 | `OMEGA_NATIVE_OMC2` unset; the old document omitted it. `v2+omc2` exits 0. |
| `x86` | 1 | `FAIL generator compiler pin`: `OMEGA_NATIVE_OMC` and the x86 Python were not in the old command. `x86+oracle` exits 0. |
| `buildfail` | 2 | `OMEGA_NATIVE_OMC` unset; the old document omitted it. `buildfail+omc` exits 0. |
| `x86-buildfail` | 1 | Not in the old document; run with no variables it fails its pin checks. `x86-buildfail+env` exits 0. |
| `freest`, `freest-x86` | 1, 1 | Runner omission: `OMEGA_SEEDED_OMC` was not passed (CI exports it job-wide). `freest+seeded` and `freest-x86+seeded`, from `runner/audit-runs-freest.sh` on the same clone, exit 0. |

## Disclosures

- An earlier pass the same day left `~/.cargo/bin` out of `PATH`, so every step with a Rust
  caller reported NOT_RUN or failed. That was a runner defect, not a repository one; it was
  discarded and the whole run was repeated with `PATH` corrected. These files are the repeat.
- `FREEST_RUNNER` is the wrapper `runner/qemu-x86-L` instead of the string `qemu-x86_64 -L
  /usr/x86_64-linux-gnu` used in `.github/workflows/portable.yml`; the wrapper execs exactly that
  command (Ubuntu QEMU 8.2.2, sha256 in `env.txt`). The x86 native suites use the QEMU 10.0.14
  oracle through `QEMU_X86_64`.
- The heavy-job lock script's check on the host service at port 18091 was not applied; that
  service was down for the whole run. The GPU was not used.
