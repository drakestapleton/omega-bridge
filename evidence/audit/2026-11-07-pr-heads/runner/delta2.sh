#!/bin/sh
# bridge106 (t_38ba341b) part 2: export the window cubins exactly as the tools/run-device-window.sh
# header says (CPU only, opens no device), compare them with the cubins #78 committed from window 3,
# then rerun the #78 dry-run and the refusals that the missing cubins masked in part 1.
# Run as: flock -o ~/handoffs/hive/queen/pool-10-11.lock taskset -c 10,11 nice -n 10 sh delta2.sh OUTDIR
set -u
W=$HOME/work/hive/t_38ba341b
R=$W/run
O=${1:?usage: delta2.sh OUTDIR}
mkdir -p "$O"
export CUDA_VISIBLE_DEVICES= TMPDIR=$W/tmp PYTHONPYCACHEPREFIX=$W/cache/pyc
S=$O/SUMMARY
: > "$S"
step() { n=$1; d=$2; shift 2; ( cd "$d" && "$@" ) > "$O/$n.log" 2>&1; rc=$?; echo "$n rc=$rc last=$(tail -n 1 "$O/$n.log")" >> "$S"; }
CU=$R/cudapp
step export-build "$CU" make -j2 artifact-export cubin-probe
mkdir -p "$CU/build/window-cubins"
step export-matmul "$CU" build/artifact-export matmul --m 16 --k 16 --n 8 \
  --contract-id 647116fc1ba1e1394982fc8ba181ce565293f160a6b56afc0f02b2128a675704 \
  --out build/window-cubins/matmul-16x16x8 --commit b774723f537cec16a359fe082b8100317a5b5490
step export-attention "$CU" build/artifact-export attention --q-heads 8 --kv-heads 1 \
  --contract-id 003696e422bba7274877ba9e01a61076ea0f862f32760cbaa06c60f85a115359 \
  --out build/window-cubins/attention-hd128-gqa8 --commit b774723f537cec16a359fe082b8100317a5b5490
{
  echo "# fresh export (this run) vs #78 committed evidence/device-window/L939-w3/cubins"
  ls -la "$CU/build/window-cubins"
  for f in "$CU"/build/window-cubins/*; do
    b=$(basename "$f"); c=$R/omega-bridge-78/evidence/device-window/L939-w3/cubins/$b
    if [ -f "$c" ]; then
      if cmp -s "$f" "$c"; then echo "SAME $b $(sha256sum < "$f" | cut -c1-64)"; else echo "DIFF $b fresh $(sha256sum < "$f" | cut -c1-64) committed $(sha256sum < "$c" | cut -c1-64)"; fi
    else echo "NOCOMMITTED $b $(sha256sum < "$f" | cut -c1-64)"; fi
  done
  ls "$R/omega-bridge-78/evidence/device-window/L939-w3/cubins/"
} > "$O/cubin-compare.log" 2>&1
echo "cubin-compare rc=0 last=$(grep -c '^SAME' "$O/cubin-compare.log") SAME $(grep -c '^DIFF' "$O/cubin-compare.log") DIFF" >> "$S"
B=$R/omega-bridge-78
D=tools/run-device-window.sh
export CUDAPP_TORCH_LIB=$W/art/libcudapp_attach.so PYTHON=$HOME/work/BridgeAttach/venv/bin/python MAXPY=$HOME/workspace/maxinterop/venv/bin/python
step 78-dryrun "$B" env CUDA_VISIBLE_DEVICES= sh $D --ledger AUDIT106 --dry-run
step 78-neg-existing-ledger "$B" env CUDA_VISIBLE_DEVICES= sh $D --ledger L939-w3 --dry-run
step 78-neg-torch-absent "$B" env CUDA_VISIBLE_DEVICES= CUDAPP_TORCH_LIB=$W/art/absent.so sh $D --ledger AUDIT106 --dry-run
step 78-neg-python-no-torch "$B" env CUDA_VISIBLE_DEVICES= PYTHON=/usr/bin/python3 sh $D --ledger AUDIT106 --dry-run
step 78-neg-device-existing-ledger "$B" env SPARK_WINDOW=NEGCTL-none sh $D --ledger L939-w3
step 78-dryrun-no-evidence-dir "$B" test ! -e evidence/device-window/AUDIT106
echo "omega-bridge-78 after: head $(git -C $B rev-parse HEAD) porcelain [$(git -C $B status --porcelain | tr '\n' ' ')]" >> "$O/SUMMARY"
echo "spark-window status after: $(spark-window status 2>&1 | head -n 1)" >> "$O/SUMMARY"
