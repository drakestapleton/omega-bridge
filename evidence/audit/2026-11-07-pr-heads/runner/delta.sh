#!/bin/sh
# bridge106 (t_38ba341b) DRA-106 audit-packet refresh: run, from fresh clones, the reviewer
# commands that the open PRs #78 (07f276fc), #79 (6d5c0ddb) and #81 (d9791209) add or change.
# CPU only. Opens no device and no spark-window; CUDA_VISIBLE_DEVICES is empty for every step.
# Run as: flock -o ~/handoffs/hive/queen/pool-10-11.lock taskset -c 10,11 nice -n 10 sh delta.sh OUTDIR
set -u
W=$HOME/work/hive/t_38ba341b
R=$W/run
O=${1:?usage: delta.sh OUTDIR}
mkdir -p "$O" "$W/tmp" "$W/cache/pyc" "$W/art"
C=$W/omc
OM1=$C/omc-734f      # tools/native PIN 734f0a39
SOMC=$C/omc-2c82     # FLOAT_PIN / omega_torch kernels 2c824805
TPY=$HOME/.venv/bin/python                      # torch 2.14.0 (pytorch/tests, #81)
APY=$HOME/work/BridgeAttach/venv/bin/python     # torch for attach/torch (#78 dry-run), read-only
MAXPY=$HOME/workspace/maxinterop/venv/bin/python
export CUDA_VISIBLE_DEVICES=
export TMPDIR=$W/tmp PYTHONPYCACHEPREFIX=$W/cache/pyc
S=$O/SUMMARY
: > "$S"
step() { n=$1; d=$2; shift 2; ( cd "$d" && "$@" ) > "$O/$n.log" 2>&1; rc=$?; echo "$n rc=$rc last=$(tail -n 1 "$O/$n.log")" >> "$S"; }

{
  echo "date $(date -u +%FT%TZ) host $(hostname) $(uname -sm)"
  for p in 78 79 81; do echo "omega-bridge-$p head $(git -C $R/omega-bridge-$p rev-parse HEAD) dirty=$(git -C $R/omega-bridge-$p status --porcelain | wc -l)"; done
  echo "cudapp head $(git -C $R/cudapp rev-parse HEAD)"
  echo "affinity $(taskset -cp $$ | sed 's/.*: //') nice $(nice)"
  for f in "$OM1" "$SOMC"; do echo "omc $(sha256sum "$f" | cut -c1-64) $(basename "$f")"; done
  echo "python3 $(python3 --version 2>&1); TPY $($TPY --version 2>&1) torch $(ls $HOME/.venv/lib/python3.12/site-packages | grep '^torch-' | sed 's/\.dist-info//')"
  echo "APY $($APY --version 2>&1); MAXPY $($MAXPY --version 2>&1)"
  echo "gcc $(gcc --version | head -n 1)"
  echo "spark-window status: $(spark-window status 2>&1 | head -n 1)"
} > "$O/ENV" 2>&1

# ---- #79 (6d5c0ddb): physical x86 receipt checker. Reads files only.
B=$R/omega-bridge-79
E=evidence/native-x86-physical-checker
step 79-check-committed-be8c5130 "$B" python3 tests/native/x86/check_physical_receipt.py evidence/native-x86-be8c5130.json
step 79-check-emulated "$B" python3 tests/native/x86/check_physical_receipt.py $E/emulated-receipt.json
step 79-check-forged "$B" python3 tests/native/x86/check_physical_receipt.py $E/forged-receipt.json
step 79-check-missing "$B" python3 tests/native/x86/check_physical_receipt.py $E/absent.json
step 79-test-mode-labels "$B" python3 tests/native/x86/test_mode_labels.py

# ---- #81 (d9791209): docs/OMEGA-TORCH.md test command and the attach/torch build gate.
B=$R/omega-bridge-81
step 81-bootstrap "$B" sh tools/bootstrap.sh
step 81-torch "$B" env OMEGA_OMC="$SOMC" $TPY -m unittest -v pytorch/tests/test_omega_torch.py
step 81-torch-wrong-omc "$B" env OMEGA_OMC="$OM1" $TPY -m unittest -v pytorch/tests/test_omega_torch.py
step 81-attach-pycompile "$B" $TPY -m py_compile attach/torch/cudapp_torch.py attach/torch/test_cudapp_torch.py
A=$W/art/stub; mkdir -p "$A"
printf 'int omega_gpu_other(void){return 0;}\n' > "$A/no.c"
gcc -fPIC -c "$A/no.c" -o "$A/no.o" && ar rc "$A/no.a" "$A/no.o"
step 81-attach-build-nosym "$B" sh attach/torch/build.sh "$A/no.a" "$A/no.so"

# ---- CUDApp inputs for #78 (CPU build only; same targets as t_a2d9375e build-inputs.sh)
step cudapp-cubin-probe "$R/cudapp" make -j2 cubin-probe
step cudapp-libomega-gpu "$R/cudapp" make -j2 libomega_gpu
step cudapp-libomega-gpu-pic "$R/cudapp" make -j2 CC="gcc -fPIC" OUT_DIR=build-pic libomega_gpu
step 81-attach-build-real "$R/omega-bridge-81" sh attach/torch/build.sh "$R/cudapp/build-pic/libomega_gpu.a" "$W/art/libcudapp_attach.so"
sha256sum "$R/cudapp/build/cubin_probe" "$R/cudapp/build/libomega_gpu.a" "$R/cudapp/build-pic/libomega_gpu.a" "$W/art/libcudapp_attach.so" > "$O/inputs.sha256" 2>&1

# ---- #78 (07f276fc): tools/run-device-window.sh dry-run + refusals, and CPU conformance.
B=$R/omega-bridge-78
D=tools/run-device-window.sh
export CUDAPP_TORCH_LIB=$W/art/libcudapp_attach.so PYTHON=$APY MAXPY
step 78-dryrun "$B" env CUDA_VISIBLE_DEVICES= sh $D --ledger AUDIT106 --dry-run
step 78-neg-no-ledger "$B" env CUDA_VISIBLE_DEVICES= sh $D --dry-run
step 78-neg-cvd0 "$B" env CUDA_VISIBLE_DEVICES=0 sh $D --ledger AUDIT106 --dry-run
step 78-neg-cvd-unset "$B" env -u CUDA_VISIBLE_DEVICES sh $D --ledger AUDIT106 --dry-run
step 78-neg-pairs4 "$B" env CUDA_VISIBLE_DEVICES= sh $D --ledger AUDIT106 --dry-run --pairs 4
step 78-neg-existing-ledger "$B" env CUDA_VISIBLE_DEVICES= sh $D --ledger L939-w3 --dry-run
step 78-neg-torch-absent "$B" env CUDA_VISIBLE_DEVICES= CUDAPP_TORCH_LIB=$W/art/absent.so sh $D --ledger AUDIT106 --dry-run
step 78-conformance-cpu "$B" env CUDA_VISIBLE_DEVICES= sh conformance/run.sh
step 78-bootstrap "$B" sh tools/bootstrap.sh
step 78-tools-test "$B" sh tools/test.sh
for p in 78 79 81; do echo "omega-bridge-$p after: head $(git -C $R/omega-bridge-$p rev-parse HEAD) porcelain [$(git -C $R/omega-bridge-$p status --porcelain | tr '\n' ' ')]"; done >> "$O/ENV"
echo "spark-window status after: $(spark-window status 2>&1 | head -n 1)" >> "$O/ENV"
echo "done $(date -u +%FT%TZ)" >> "$O/ENV"
