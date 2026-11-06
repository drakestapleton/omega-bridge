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
: # header kept from first pass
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
NEXT_OMC=$HOME/work/hive/BridgeCompiler/W106Audit/omega-next/seed/out/omc
note "extra pass (same clone, after first pass)"
sha256sum $NEXT_OMC | sed "s#$HOME#~#g" >>$O/env.txt
echo "omega_next_head=$(git -C $HOME/work/hive/BridgeCompiler/W106Audit/omega-next rev-parse HEAD)" >>$O/env.txt
sed -i '/^seeded-next\tNOT_RUN/d' $RC
# native-float first pass omitted OMEGA_NATIVE_FLOAT_OMC (runner omission; the doc now prints it).
r native-float+float "OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_FLOAT_OMC=$SOMC ZIG=$ZIG GO=$GO" python3 tests/native/float.py
r native-float-next "OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_FLOAT_PROFILE=next OMEGA_NATIVE_FLOAT_NEXT_OMC=$NEXT_OMC ZIG=$ZIG GO=$GO" python3 tests/native/float.py
r seeded-next "OMEGA_SEEDED_NEXT_OMC=$NEXT_OMC" python3 tests/seeded_next.py
r neg-float-wrong-pin "OMEGA_NATIVE_OMC=$OMC OMEGA_NATIVE_FLOAT_OMC=$OMC ZIG=$ZIG GO=$GO" python3 tests/native/float.py
note "extra done"
