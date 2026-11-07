# AUDIT_SCOPE.md clean-clone run, 2026-11-06, candidate revision d8174edd

Every command in `AUDIT_SCOPE.md` "Run every test" was run from a fresh clone of
`d8174eddf953ad53e16f19eb5841459df99e24bb` (`main` after #74; contains #77) on one Linux AArch64
host (DGX Spark, `uname` in `env.txt`). Status: EXERCISED on that host. This is not hardware
qualification and not the independent review; the outside reviewer is Drake's choice. The
revision is a candidate pending Drake's release-candidate choice. Device steps are NOT_RUN: no GPU
window was authorized (DRA-106 lane rules forbid the GPU).

## Files

- `rc.tsv`: one row per step: name, exit code, wall seconds, the environment passed, the command.
- `logs/<step>.log`: combined stdout and stderr of each step; the home directory prefix is
  replaced by `~`, nothing else is changed.
- `run.log`: start and end times; `env.txt`: tool versions, the sha256 of every compiler, QEMU
  and the device compiler source, and the CUDApp, omega-mv and draft-1049 revisions used.
- `runner/audit-runs.sh`: first pass (clone, environment capture, all document rows).
  `runner/audit-runs-extra.sh` and `runner/audit-runs-extra2.sh`: later passes on the same clone
  (see below). `runner/qemu-x86-L` execs `qemu-x86_64 -L /usr/x86_64-linux-gnu`.
  These runner files are historical receipts (the exact commands behind the logs), not part of
  the product, CI or any gate; a repeat audit follows `AUDIT_SCOPE.md`.

## How the steps ran

- Each step runs under `env -i` with only `HOME`, `PATH` (Zig 0.13.0, Go 1.27.3, `~/.cargo/bin`,
  `/usr/local/bin:/usr/bin:/bin`), `GOCACHE`, `TMPDIR`, `LANG`, `CUDA_VISIBLE_DEVICES=` (empty)
  and the variables listed in its `rc.tsv` row.
- Every step: `flock` on the shared lane CPU lock, then
  `bwrap --dev-bind / / --dev /dev --proc /proc -- taskset -c 16,17 nice -n 10`.
- The working tree is under the home directory, not `/dev/shm`: `bwrap --dev /dev` mounts a fresh
  `/dev` and hides `/dev/shm`, so a first attempt from `/dev/shm` could not see its own clone
  (every row exited 2 or 127 with "No such file"). That attempt was discarded before any test ran.
- `OMEGA_NATIVE_DEVICE_OMC2` is the seed-only rebuild of omega-mv `dbedb2ca`
  (`evidence/native-v2-compiler-profile/device-source-rebuild.txt`). `NEXT_OMC` was rebuilt here
  from omega-mv `7e93ca8e` (#1049) with `sh seed/omega-from-seed.sh` (rc 0, `RC=0`) and matches
  the `d89bdc08…` pin.

## Rows that exit nonzero, and why

| Step | Exit | Cause |
|---|---|---|
| `native-float` | 1 | Runner omission: `OMEGA_NATIVE_FLOAT_OMC` not passed; `tools/native` refuses `--float` without it. The command was also missing from the previous document. `native-float+float` exits 0. |
| `neg-v2-no-host` | 2 | Negative control, expected red: `tests/native/v2/run.sh` without `OMEGA_NATIVE_HOST_OMC2` refuses before running. |
| `neg-float-wrong-pin` | 1 | Negative control, expected red: the baseline `734f0a39…` compiler passed as `OMEGA_NATIVE_FLOAT_OMC`; `tools/native` refuses with `float omc sha256 734f…, pinned 2c82…`. |
| `neg-x86-bad-qemu` | 1 | Negative control, expected red: Ubuntu QEMU 8.2.2 as `QEMU_X86_64`; the suite refuses it (`QEMU-ORACLE-UNUSABLE sigframe: … RSP+8 misaligned by 8 bytes`). |

The first pass's `neg-x86-bad-qemu` row exited 1 for the wrong reason (`FAIL output directory must
be empty`, because the passing `x86` row had already filled `build/native-x86`). It was removed
from `rc.tsv` (its start and end remain in `run.log`) and rerun by `audit-runs-extra2.sh` into an
empty directory, where it fails on the QEMU probe as intended.

`seeded-next` was NOT_RUN in the first pass (pinned compiler absent); `audit-runs-extra.sh` built
it and replaced that row with a run.

`conformance-device` and `device-window` are NOT_RUN: GB10 inside an authorized spark-window only.
