#!/bin/sh
# One-shot GB10 device qualification for every row of MISSION-REPORT.md §3 that
# a window can unblock. Requires an authorized window: the ledger (--ledger)
# must be in the coordinator's CHIP-RESERVED allow-list, otherwise spark-window
# exits 3 and this stops.
#
#   sh tools/run-device-window.sh --ledger L679            # device run (needs Drake's window)
#   CUDA_VISIBLE_DEVICES= sh tools/run-device-window.sh --ledger L679 --dry-run
#
# Device mode does, in order, inside ONE window:
#   1. cubin_probe load+launch of the exported matmul and GQA cubins
#   2. conformance/run.sh --device (Omega native + MAX 26.7 max_runner.py --device gpu,
#      matmul and GQA, each judged by the independent oracle)
#   3. paired runs: conformance/run.sh --device repeated PAIRS times (default 5, minimum 5)
#   4. attach/torch/test_cudapp_torch.py (PR #30) against CUDAPP_TORCH_LIB
# Raw stdout/stderr and rc of every step go to evidence/device-window/<ledger>/.
# Never resets the GPU, changes the driver, or touches the serving process.
#
# --dry-run opens nothing: no spark-window, no probe, no python, no device
# file. It refuses unless CUDA_VISIBLE_DEVICES is set and empty, prints the
# plan, and checks that every input file exists. rc 0 = plan complete.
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
mm_cubin="$cudapp/evidence/MAX-INTEROP/68/matmul-16x16x8.cubin"
gqa_cubin="$cudapp/evidence/MAX-INTEROP/68/attention-hd128-gqa8.cubin"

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
need() { if [ -e "$1" ]; then echo "OK      $1"; else echo "MISSING $1"; missing=1; fi; }

plan() {
  step cubin-matmul "$cudapp/build/cubin_probe" "$mm_cubin" omega_matmul_bf16 16 16 8
  step cubin-gqa "$cudapp/build/cubin_probe" "$gqa_cubin" omega_gqa_attention_causal 2 8 1
  step conformance-device "$here/conformance/run.sh" --device
  i=1
  while [ "$i" -le "$pairs" ]; do step "pair$i-conformance-device" "$here/conformance/run.sh" --device; i=$((i + 1)); done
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
  echo "WOULD: spark-window open $name --ledger $ledger --gb10 shared --quiet none --lease 10"
  plan
  echo "INPUTS"
  missing=0
  need "$cudapp/build/cubin_probe"; need "$mm_cubin"; need "$gqa_cubin"
  need "$here/conformance/run.sh"; need "$here/conformance/max_runner.py"
  need "$here/attach/torch/test_cudapp_torch.py"; need "$torchlib"
  need "${MAXPY:-$HOME/workspace/maxinterop/venv/bin/python}"; need "$cudapp/build/libomega_gpu.a"
  echo "ROWS $n (2 cubin + 1 conformance + $pairs paired + 1 torch); GPU rows NOT_RUN"
  if [ "$missing" = 1 ]; then echo "DRY-RUN INCOMPLETE: build missing inputs before the window"; exit 1; fi
  echo "DRY-RUN PASS: plan complete, no device opened"
  exit 0
fi

mkdir -p "$out"
: >"$out/rc.txt"
if [ -z "${SPARK_WINDOW:-}" ]; then
  spark-window open "$name" --ledger "$ledger" --gb10 shared --quiet none --lease 10
  opened=1
else
  opened=0
fi
trap '[ "$opened" = 1 ] && spark-window close "$name" 2>/dev/null || true' EXIT
plan
[ "$fail" = 0 ] && echo "DEVICE WINDOW $ledger: all $n rows rc=0" || echo "DEVICE WINDOW $ledger: FAIL (see $out/rc.txt)"
exit "$fail"
