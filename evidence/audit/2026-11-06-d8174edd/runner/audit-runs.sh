#!/bin/sh
# DRA-106 refresh: run every AUDIT_SCOPE.md reviewer command from a clean clone of REV.
# Each step: env -i with only its named variables, CUDA_VISIBLE_DEVICES= (no accelerator),
# flock on the lane CPU lock, bwrap, taskset -c 16,17, nice -n 10. Device rows are NOT_RUN.
set -u
REV=${REV:?bridge revision}
R=$HOME/work/hive/BridgeCompiler/W106Audit/run  # not /dev/shm: bwrap --dev /dev hides it
O=$R/out
W=$R/omega-bridge
LOCK=/dev/shm/hive/BridgeCompiler/cpu.lock
OMC=/tmp/sweep/L7/omc-734f
OMC2=/tmp/bridge-v2-profile/omega-hoist-original/seed/out/omc
HOST_OMC2=/tmp/sweep/L7/omc-c000
DEVICE_OMC2=/tmp/bridge74-device-rebuild-dbedb2ca/seed/out/omc
DEVICE_SOURCE=/tmp/bridge74-device-rebuild-dbedb2ca/seed/omc/omc.om
XOMC=/tmp/sweep/L7/omc-be8c
SOMC=/tmp/sweep/L7/omc-2c82
QORACLE=$HOME/.local/opt/qemu-oracle-10.0.14/build/qemu-x86_64
XPY=/tmp/sweep/tools/py-x86/python/bin/python3.12
XLIB=/tmp/sweep/tools/py-x86/python/lib
ZIG=$HOME/.local/opt/zig-linux-aarch64-0.13.0/zig
GO=$HOME/.local/opt/go1.27.3/bin/go
MAXPY=$HOME/workspace/maxinterop/venv/bin/python
OMEGA_REPO=$HOME/work/cudastack/omega-mv
BPATH=$HOME/.local/opt/zig-linux-aarch64-0.13.0:$HOME/.local/opt/go1.27.3/bin:$HOME/.cargo/bin:/usr/local/bin:/usr/bin:/bin
X86ENV="OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_X86_OMC=$XOMC QEMU_X86_64=$QORACLE OMEGA_NATIVE_X86_PYTHON=$XPY OMEGA_NATIVE_X86_LIBPATH=$XLIB"
SEED=$W/build/bootstrap/omc
mkdir -p $O $R/tmp $R/gocache
RC=$O/rc.tsv
printf 'step\trc\twall_s\tenv\tcommand\n' >$RC
printf '#!/bin/sh\nexec qemu-x86_64 -L /usr/x86_64-linux-gnu "$@"\n' >$O/qemu-x86-L && chmod +x $O/qemu-x86-L
note() { echo "$(date -u +%FT%TZ) $*" >>$O/run.log; }
r() {
  n=$1 e=$2; shift 2
  s=$(date +%s); note "start $n"
  (cd $W && flock -w 14400 $LOCK env -i HOME=$HOME PATH=$BPATH GOCACHE=$R/gocache TMPDIR=$R/tmp \
     LANG=C.UTF-8 CUDA_VISIBLE_DEVICES= $e \
     bwrap --dev-bind / / --dev /dev --proc /proc -- taskset -c 16,17 nice -n 10 "$@") >$O/$n.log 2>&1
  rc=$?; printf '%s\t%s\t%s\t%s\t%s\n' "$n" "$rc" "$(( $(date +%s) - s ))" "$e" "$*" | sed "s#$HOME#~#g" >>$RC
  note "end $n rc=$rc"
}
nr() { printf '%s\tNOT_RUN\t-\t-\t%s\n' "$1" "$2" >>$RC; }

note "clone"
rm -rf $W $R/cudapp $R/cudapp-dbb1
git clone -q --filter=blob:none https://github.com/aien-dev/omega-bridge $W && git -C $W checkout -q "$REV" || { note "clone failed"; exit 2; }
git clone -q --filter=blob:none https://github.com/aien-dev/CUDApp $R/cudapp && git -C $R/cudapp checkout -q ab025d04
git clone -q --filter=blob:none https://github.com/aien-dev/CUDApp $R/cudapp-dbb1 && git -C $R/cudapp-dbb1 checkout -q dbb1b5002fd7d96ff4695b2da4dcb3238db226c2
{
  echo "bridge_head=$(git -C $W rev-parse HEAD)"
  echo "cudapp_sibling_head=$(git -C $R/cudapp rev-parse HEAD)"
  echo "cudapp_freest_head=$(git -C $R/cudapp-dbb1 rev-parse HEAD)"
  echo "date_utc=$(date -u +%FT%TZ)"
  echo "uname=$(uname -srm)"
  echo "gcc=$(gcc --version | head -1)"
  echo "x86_64-linux-gnu-gcc=$(x86_64-linux-gnu-gcc --version | head -1)"
  echo "python3=$(python3 --version)"
  echo "zig=$($ZIG version)"
  echo "go=$($GO version)"
  echo "rustc=$(PATH=$BPATH rustc --version)"
  echo "qemu_oracle=$($QORACLE --version | head -1)"
  echo "qemu_bad=$(/usr/bin/qemu-x86_64 --version | head -1)"
  echo "omega_repo_head=$(git -C $OMEGA_REPO rev-parse HEAD)"
  for f in $OMC $OMC2 $HOST_OMC2 $DEVICE_OMC2 $XOMC $SOMC $QORACLE $DEVICE_SOURCE; do sha256sum $f; done
} 2>&1 | sed "s#$HOME#~#g" >$O/env.txt

# conformance/build.sh defaults CUDAPP to ../../cudapp relative to conformance/.
r cudapp-make "" make -C ../cudapp all
r bootstrap "" sh tools/bootstrap.sh
r build "" tools/build.sh
r test "" tools/test.sh
r attachments "" python3 tests/attachments.py
r native "OMEGA_NATIVE_OMC=$OMC" sh tests/native/run.sh
r v2 "OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_OMC2=$OMC2 OMEGA_NATIVE_HOST_OMC2=$HOST_OMC2 OMEGA_NATIVE_DEVICE_OMC2=$DEVICE_OMC2 OMEGA_NATIVE_OMC2_SOURCE=$DEVICE_SOURCE" sh tests/native/v2/run.sh
r v2-verdict "" python3 tests/native/v2/test_verdict.py
r kinds "OMEGA_NATIVE_OMC=$OMC" sh tests/native/kinds.sh
r g1 "OMEGA_NATIVE_OMC=$OMC" sh tests/native/g1/run.sh
r x86 "$X86ENV" sh tests/native/x86/run.sh
r buildfail "OMEGA_NATIVE_OMC=$OMC ZIG=$ZIG GO=$GO" sh tests/native/test_build_failures.sh
r x86-buildfail "$X86ENV OMEGA_NATIVE_X86_BAD_QEMU=/usr/bin/qemu-x86_64" python3 tests/native/x86/test_build_failures.py
r seeded "OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=$SEED" python3 tests/seeded.py
r seeded-float "OMEGA_SEEDED_OMC=$SOMC" python3 tests/seeded_float.py
r freest "OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=$SEED FREEST_CUDAPP_ROOT=$R/cudapp-dbb1" python3 tests/freest.py
r freest-x86 "OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=$SEED FREEST_CUDAPP_ROOT=$R/cudapp-dbb1 CC=x86_64-linux-gnu-gcc FREEST_RUNNER=$O/qemu-x86-L" python3 tests/freest.py
r freest-views "OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=$SEED" python3 tests/freest_views.py
# Present on main and run by portable.yml, not listed in AUDIT_SCOPE.md at 2954d46:
r seeded-views "OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=$SEED" python3 tests/seeded_views.py
r seeded-runtime-views "OMEGA_SEEDED_OMC=$SOMC OMEGA_SEED=$SEED" python3 tests/seeded_runtime_views.py
r native-float "OMEGA_NATIVE_OMC=$OMC ZIG=$ZIG GO=$GO" python3 tests/native/float.py
r gpu-adapter-build "OMEGA_SEED=$SEED" sh tools/build-gpu-adapter.sh
r gpu-adapter-test "" python3 tests/gpu/test_gpu_adapter.py
r conformance "MAXPY=$MAXPY" conformance/run.sh
r max-cpu-evidence-test "" python3 max-cpu/test_run_evidence.py
r max-cpu "MAXPY=$MAXPY OMEGA_REPO=$OMEGA_REPO" max-cpu/run.sh
# Negative controls: a known-red configuration must stay red.
r neg-v2-no-host "OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_OMC2=$OMC2" sh tests/native/v2/run.sh
r neg-x86-bad-qemu "OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_X86_OMC=$XOMC QEMU_X86_64=/usr/bin/qemu-x86_64 OMEGA_NATIVE_X86_PYTHON=$XPY OMEGA_NATIVE_X86_LIBPATH=$XLIB" sh tests/native/x86/run.sh
nr seeded-next "OMEGA_SEEDED_NEXT_OMC=<d89bdc08… draft-1049 compiler> python3 tests/seeded_next.py (pinned compiler not present on host)"
nr conformance-device "conformance/run.sh --device (GB10 inside an authorized spark-window)"
nr device-window "tools/run-device-window.sh --ledger <ID> (GB10 inside an authorized spark-window)"
note "done"
