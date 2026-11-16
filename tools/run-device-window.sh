#!/bin/sh
# One-shot GB10 device qualification for every row of MISSION-REPORT.md §3 that
# a window can unblock. Opens ONE exclusive spark-window (chip lock exclusive,
# no quiet lock: the rows compare values, so their timings are shared-machine
# diagnostics, not speed receipts), waits its turn in line, and closes the
# window by its id when done or on any exit.
#
#   sh tools/run-device-window.sh --ledger L679            # device run (needs an authorized lease)
#   CUDA_VISIBLE_DEVICES= sh tools/run-device-window.sh --ledger L679 --dry-run
#
# Device mode does, in order, inside ONE window:
#   1. cubin_probe on cubins exported by the CURRENT CUDApp writer (CUBIN_DIR):
#      matmul 16x16x8 load + launch against the probe's fp32 oracle; GQA
#      (hq 8, hkv 1, hd 128) load + symbol resolve only (cubin_probe launches the
#      matmul ABI; an attention launch needs an attention probe, MAX Gate 3);
#      negative control: the pre-fix image committed in CUDApp
#      evidence/MAX-INTEROP/68 (no .note.nv.tkinfo, CUDApp#202) must be rejected.
#   2. conformance/run.sh --device (Omega native + MAX 26.7 max_runner.py --device gpu,
#      matmul and GQA, each judged by the independent oracle)
#   3. paired runs: conformance/run.sh --device repeated PAIRS times (default 5, minimum 5)
#   4. attach/torch/test_cudapp_torch.py (PR #30) against CUDAPP_TORCH_LIB
# Export the cubins on the CPU before the window (opens no device; the exporter
# refuses an existing file, so use an empty CUBIN_DIR):
#   (cd $CUDAPP && make artifact-export cubin-probe && mkdir -p build/window-cubins &&
#    build/artifact-export matmul --m 16 --k 16 --n 8 \
#      --contract-id 647116fc1ba1e1394982fc8ba181ce565293f160a6b56afc0f02b2128a675704 \
#      --out build/window-cubins/matmul-16x16x8 --commit $(git rev-parse HEAD) &&
#    build/artifact-export attention --q-heads 8 --kv-heads 1 \
#      --contract-id 003696e422bba7274877ba9e01a61076ea0f862f32760cbaa06c60f85a115359 \
#      --out build/window-cubins/attention-hd128-gqa8 --commit $(git rev-parse HEAD))
# The exported cubins and manifests are copied into the evidence directory.
# Raw stdout/stderr and rc of every step go to evidence/device-window/<ledger>/,
# with the window id, host and source identity in window.txt and each
# conformance row's device result files (.json metadata + .bin output) in
# <row>.out/. Never resets the GPU, changes the driver, or touches the serving
# process.
#
# --dry-run opens nothing: no spark-window, no probe, no device file. It
# refuses unless CUDA_VISIBLE_DEVICES is set and empty, prints the plan, and
# checks that every input file exists and that $PYTHON can find torch (an
# importlib find_spec lookup; torch itself is not imported). rc 0 = plan complete.
set -eu
ledger="" dry=0 pairs=${PAIRS:-5}
while [ $# -gt 0 ]; do
  case $1 in
    --ledger) [ $# -ge 2 ] || { echo "REFUSE: --ledger needs an ID" >&2; exit 2; }; ledger=$2; shift 2 ;;
    --dry-run) dry=1; shift ;;
    --pairs) pairs=$2; shift 2 ;;
    *) echo "unknown $1" >&2; exit 2 ;;
  esac
done
[ -n "$ledger" ] || { echo "REFUSE: no ledger id; usage: run-device-window.sh --ledger ID [--dry-run] [--pairs N]" >&2; exit 2; }
case $ledger in *[!A-Za-z0-9._-]*) echo "REFUSE: ledger id must match [A-Za-z0-9._-]+" >&2; exit 2 ;; esac
case $pairs in ''|*[!0-9]*) echo "REFUSE: --pairs must be an integer" >&2; exit 2 ;; esac
[ "$pairs" -ge 5 ] || { echo "REFUSE: --pairs $pairs < 5" >&2; exit 2; }

here=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cudapp=${CUDAPP:-$here/../cudapp}
torchlib=${CUDAPP_TORCH_LIB:-$here/attach/torch/libcudapp_attach.so}
out="$here/evidence/device-window/$ledger"
name="maxinterop-device-$ledger"
cubins=${CUBIN_DIR:-$cudapp/build/window-cubins}
mm_cubin="$cubins/matmul-16x16x8.cubin"
gqa_cubin="$cubins/attention-hd128-gqa8.cubin"
# Pre-fix writer output (CUDApp evidence/MAX-INTEROP/G2/README.md: "do not use it
# as the current writer's output"); only ever the expected-reject control.
stale_cubin="$cudapp/evidence/MAX-INTEROP/68/matmul-16x16x8.cubin"

# step NAME CMD...: one plan row. Dry-run prints; device mode runs under spark-window.
n=0 fail=0
step() {
  n=$((n + 1)); label=$(printf '%02d-%s' "$n" "$1"); shift
  if [ "$dry" = 1 ]; then echo "PLAN $label: spark-window run $*"; return 0; fi
  set +e
  spark-window run "$@" >"$out/$label.log" 2>&1
  rc=$?
  set -e
  echo "$label rc=$rc" | tee -a "$out/rc.txt"
  [ "$rc" = 0 ] || fail=1
}
# conf_step NAME: one conformance/run.sh --device row. Device results of an earlier
# row are removed first, so <row>.out/ only ever holds files this row wrote.
cbuild="$here/conformance/build"
conf_step() {
  if [ "$dry" != 1 ]; then rm -f "$cbuild"/omega-gpu-* "$cbuild"/max-gpu-*; fi
  step "$1" "$here/conformance/run.sh" --device
  if [ "$dry" != 1 ]; then
    mkdir -p "$out/$label.out"
    for f in "$cbuild"/omega-gpu-* "$cbuild"/max-gpu-*; do if [ -e "$f" ]; then cp "$f" "$out/$label.out/"; fi; done
    (cd "$out/$label.out" && sha256sum -- * 2>/dev/null) >"$out/$label.out.sha256" || true
  fi
}
need() { if [ -e "$1" ]; then echo "OK      $1"; else echo "MISSING $1"; missing=1; fi; }

plan() {
  step cubin-matmul "$cudapp/build/cubin_probe" "$mm_cubin" omega_matmul_bf16 16 16 8
  step cubin-gqa-load "$cudapp/build/cubin_probe" --load-only "$gqa_cubin" omega_gqa_attention_causal 2 8 1
  step cubin-stale-reject "$cudapp/build/cubin_probe" --expect-reject "$stale_cubin" omega_matmul_bf16 16 16 8
  conf_step conformance-device
  i=1
  while [ "$i" -le "$pairs" ]; do conf_step "pair$i-conformance-device"; i=$((i + 1)); done
  step torch-cudapp env CUDAPP_TORCH_LIB="$torchlib" PYTHONPATH="$here/attach/torch" \
    "${PYTHON:-python3}" "$here/attach/torch/test_cudapp_torch.py" "$out/torch-receipt.json"
}

if [ "$dry" = 1 ]; then
  if [ "${CUDA_VISIBLE_DEVICES-unset}" = unset ] || [ -n "${CUDA_VISIBLE_DEVICES}" ]; then
    echo "REFUSE: dry-run requires CUDA_VISIBLE_DEVICES set and empty (got '${CUDA_VISIBLE_DEVICES-unset}')" >&2
    exit 3
  fi
  [ -z "${SPARK_WINDOW:-}" ] || { echo "REFUSE: dry-run inside an open SPARK_WINDOW=$SPARK_WINDOW" >&2; exit 3; }
  echo "DRY-RUN ledger=$ledger window=$name pairs=$pairs out=evidence/device-window/$ledger"
  echo "WOULD: spark-window open $name --ledger $ledger --gb10 exclusive --quiet none --lease 20 --wait"
  plan
  echo "INPUTS"
  missing=0
  need "$cudapp/build/cubin_probe"; need "$mm_cubin"; need "$gqa_cubin"; need "$stale_cubin"
  need "$here/conformance/run.sh"; need "$here/conformance/max_runner.py"
  need "$here/attach/torch/test_cudapp_torch.py"; need "$torchlib"
  need "${MAXPY:-$HOME/workspace/maxinterop/venv/bin/python}"; need "$cudapp/build/libomega_gpu.a"
  py=${PYTHON:-python3}
  if "$py" -c 'import importlib.util, sys; sys.exit(importlib.util.find_spec("torch") is None)' 2>/dev/null; then
    echo "OK      torch importable by PYTHON=$py"
  else
    echo "MISSING torch for PYTHON=$py (set PYTHON to an interpreter with torch)"; missing=1
  fi
  if [ -e "$out" ]; then echo "EXISTS  $out (device mode refuses to overwrite evidence)"; missing=1; fi
  echo "ROWS $n (3 cubin + 1 conformance + $pairs paired + 1 torch); GPU rows NOT_RUN"
  if [ "$missing" = 1 ]; then echo "DRY-RUN INCOMPLETE: build missing inputs before the window"; exit 1; fi
  echo "DRY-RUN PASS: plan complete, no device opened"
  exit 0
fi

# Evidence is additions only: a second run under the same ledger id never overwrites the first.
# mkdir (no -p) is the check: it creates the directory or fails, in one step, so of two
# concurrent runs with the same new ledger id exactly one gets past this line
# (control: tests/device-window/race.om). This file is existing shell kept as a
# migration; its Omega successor is tools/run-device-window.om (Linear DRA-441), and
# this file is removed once a leased window run by the successor matches its rows.
mkdir -p "$here/evidence/device-window"
if ! mkdir "$out" 2>/dev/null; then
  if [ -e "$out" ]; then
    echo "REFUSE: $out exists; evidence is never overwritten, use a new --ledger id" >&2
  else
    echo "REFUSE: cannot create $out" >&2
  fi
  exit 2
fi
: >"$out/rc.txt"
opened=0 wid=""
trap '[ "$opened" = 1 ] && spark-window close "$wid" || true' EXIT
trap 'exit 130' INT TERM
if [ -z "${SPARK_WINDOW:-}" ]; then
  wid=$(spark-window open "$name" --ledger "$ledger" --gb10 exclusive --quiet none --lease 20 --wait) ||
    { echo "REFUSE: spark-window open failed; no row ran" >&2; exit 3; }
  opened=1
else
  wid=$SPARK_WINDOW
fi
{
  echo "window_id $wid"
  echo "opened_here $opened"
  echo "host $(hostname)"
  echo "start_utc $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "bridge_head $(git -C "$here" rev-parse HEAD 2>/dev/null || echo unknown)"
  echo "bridge_dirty $(git -C "$here" status --porcelain --untracked-files=no 2>/dev/null | wc -l)"
  echo "cudapp_head $(git -C "$cudapp" rev-parse HEAD 2>/dev/null || echo unknown)"
  echo "script_sha256 $(sha256sum < "$0" | cut -d' ' -f1)"
  for f in "$cudapp/build/cubin_probe" "$mm_cubin" "$gqa_cubin" "$stale_cubin" "$torchlib" "$cudapp/build/libomega_gpu.a"; do
    echo "input_sha256 $(sha256sum < "$f" | cut -d' ' -f1) $(basename "$(dirname "$f")")/$(basename "$f")"
  done
  echo "pairs $pairs"
} >"$out/window.txt"
mkdir -p "$out/cubins"
cp "$cubins"/matmul-16x16x8.* "$cubins"/attention-hd128-gqa8.* "$out/cubins/"
plan
echo "end_utc $(date -u +%Y-%m-%dT%H:%M:%SZ)" >>"$out/window.txt"
[ "$fail" = 0 ] && echo "DEVICE WINDOW $ledger: all $n rows rc=0" || echo "DEVICE WINDOW $ledger: FAIL (see $out/rc.txt)"
exit "$fail"
