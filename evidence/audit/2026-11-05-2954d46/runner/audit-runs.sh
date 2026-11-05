#!/bin/sh
# DRA-106: run every AUDIT_SCOPE.md command (and the unlisted tests on main) from clean clones.
# Each step runs under env -i with only the variables named in its "env" column, so a missing
# requirement shows up as a failure of the doc-exact row and a separate labeled variant row.
# Heavy steps (MAX): MemAvailable >= 20 GiB and /tmp/pdra4-heavy.lock, cores 5-9 (DRA-102 A.2;
# heavy.sh's 18091=200 clause not applied, 18091 down). Device steps are NOT_RUN (GPU gate).
set -u
REV=${REV:?bridge revision}
A=/tmp/sweep/A106b
O=$A/out
W=$A/omega-bridge
L7=/tmp/sweep/L7
ZIGD=$HOME/.local/opt/zig-linux-aarch64-0.13.0
GOD=$HOME/.local/opt/go1.27.3/bin
BPATH=$ZIGD:$GOD:$HOME/.cargo/bin:/usr/local/bin:/usr/bin:/bin
MAXPY=$HOME/workspace/maxinterop/venv/bin/python
QORACLE=~/work/bridge-x86/build/qemu-oracle/build/qemu-x86_64
mkdir -p $O
RC=$O/rc.tsv
printf 'step\trc\twall_s\tenv\tcommand\n' >$RC
note() { echo "$(date -u +%FT%TZ) $*" >>$O/run.log; }

# r STEP "ENV ..." CMD... : light step, cores 0-4,15-19
r() {
  n=$1 e=$2; shift 2
  s=$(date +%s); note "start $n"
  (cd $W && env -i HOME=$HOME PATH=$BPATH GOCACHE=$A/gocache LANG=C.UTF-8 $e \
     nice -n 19 taskset -c 0-4,15-19 "$@") >$O/$n.log 2>&1
  rc=$?; printf '%s\t%s\t%s\t%s\t%s\n' "$n" "$rc" "$(( $(date +%s) - s ))" "$e" "$*" >>$RC
  note "end $n rc=$rc"
}
# h STEP "ENV ..." CMD... : heavy MAX step behind the box-wide lock, cores 5-9
h() {
  n=$1 e=$2; shift 2
  while :; do
    avail=$(awk '/^MemAvailable/{print int($2/1048576)}' /proc/meminfo)
    [ "$avail" -ge 20 ] && break
    note "$n waiting MemAvailable=${avail}G"; sleep 60
  done
  s=$(date +%s); note "start $n mem_available_kib=$(awk '/^MemAvailable/{print $2}' /proc/meminfo)"
  (cd $W && env -i HOME=$HOME PATH=$BPATH LANG=C.UTF-8 TMPDIR=/dev/shm $e \
     flock -w 14400 /tmp/pdra4-heavy.lock taskset -c 5-9 nice -n 19 ionice -c3 "$@") >$O/$n.log 2>&1
  rc=$?; printf '%s\t%s\t%s\t%s\t%s\n' "$n" "$rc" "$(( $(date +%s) - s ))" "$e" "$*" >>$RC
  note "end $n rc=$rc"
}
nr() { printf '%s\tNOT_RUN\t-\t-\t%s\n' "$1" "$2" >>$RC; }

note "clone"
rm -rf $W $A/cudapp $A/cudapp-dbb1
git clone -q https://github.com/aien-dev/omega-bridge $W && git -C $W checkout -q "$REV" || { note "clone failed"; exit 2; }
git clone -q https://github.com/aien-dev/CUDApp $A/cudapp && git -C $A/cudapp checkout -q ab025d04
git clone -q https://github.com/aien-dev/CUDApp $A/cudapp-dbb1 && git -C $A/cudapp-dbb1 checkout -q dbb1b5002fd7d96ff4695b2da4dcb3238db226c2
{
  echo "bridge_head=$(git -C $W rev-parse HEAD)"
  echo "cudapp_sibling_head=$(git -C $A/cudapp rev-parse HEAD)"
  echo "cudapp_freest_head=$(git -C $A/cudapp-dbb1 rev-parse HEAD)"
  echo "date_utc=$(date -u +%FT%TZ)"
  echo "uname=$(uname -srm)"
  echo "gcc=$(gcc --version | head -1)"
  echo "x86_64-linux-gnu-gcc=$(x86_64-linux-gnu-gcc --version | head -1)"
  echo "python3=$(python3 --version 2>&1)"
  echo "zig=$($ZIGD/zig version)"
  echo "go=$($GOD/go version)"
  echo "rustc=$(rustc --version)"
  echo "qemu_path=$(qemu-x86_64 --version | head -1) sha256=$(sha256sum </usr/bin/qemu-x86_64 | cut -c1-64)"
  echo "qemu_oracle=$($QORACLE --version | head -1) sha256=$(sha256sum <$QORACLE | cut -c1-64)"
  echo "max=$($MAXPY -c 'import importlib.metadata as m; print(m.version("max"))' 2>&1)"
  for f in omc-734f omc-13ce omc-be8c omc-2c82; do echo "$f=$(sha256sum <$L7/$f | cut -c1-64)"; done
  echo "omega_repo_55f9b0af=$(git -C $HOME/workspace/omega rev-parse 55f9b0af)"
  echo "omega_repo_ec07d25d=$(git -C $HOME/workspace/omega rev-parse ec07d25d)"
} >$O/env.txt 2>&1

note "cudapp make"
s=$(date +%s); nice -n 19 taskset -c 0-4,15-19 make -C $A/cudapp -j4 all >$O/cudapp-make.log 2>&1
printf 'cudapp-make\t%s\t%s\t-\tmake -C ../cudapp all\n' "$?" "$(( $(date +%s) - s ))" >>$RC

OMC=OMEGA_NATIVE_OMC=$L7/omc-734f
X86="OMEGA_NATIVE_X86_OMC=$L7/omc-be8c"
X86F="$X86 $OMC QEMU_X86_64=$QORACLE OMEGA_NATIVE_X86_PYTHON=/tmp/sweep/tools/py-x86/python/bin/python3.12 OMEGA_NATIVE_X86_LIBPATH=/tmp/sweep/tools/py-x86/python/lib"

# AUDIT_SCOPE.md "Build from source at a pin"
r bootstrap "" sh tools/bootstrap.sh
r build "" tools/build.sh
# AUDIT_SCOPE.md "Run every test", in order
r test "" tools/test.sh
r attachments "" python3 tests/attachments.py
r native "$OMC" sh tests/native/run.sh
r v2 "$OMC" sh tests/native/v2/run.sh
r v2+omc2 "$OMC OMEGA_NATIVE_OMC2=$L7/omc-13ce" sh tests/native/v2/run.sh
r kinds "$OMC" sh tests/native/kinds.sh
r x86 "$X86" sh tests/native/x86/run.sh
r x86+oracle "$X86F" sh tests/native/x86/run.sh
r buildfail "" sh tests/native/test_build_failures.sh
r buildfail+omc "$OMC ZIG=$ZIGD/zig" sh tests/native/test_build_failures.sh
r gpu-adapter-build "OMEGA_SEED=build/bootstrap/omc" sh tools/build-gpu-adapter.sh
r gpu-adapter-test "" python3 tests/gpu/test_gpu_adapter.py
h conformance "MAXPY=$MAXPY" conformance/run.sh
r max-cpu-evidence-test "" python3 max-cpu/test_run_evidence.py
h max-cpu "MAXPY=$MAXPY" max-cpu/run.sh
nr conformance-device "conformance/run.sh --device (GB10 inside an authorized spark-window)"
nr device-window "tools/run-device-window.sh --ledger <ID> (GB10 inside an authorized spark-window)"
# On main but not in AUDIT_SCOPE.md
r g1 "$OMC" sh tests/native/g1/run.sh
r v2-verdict "" python3 tests/native/v2/test_verdict.py
r x86-buildfail "" python3 tests/native/x86/test_build_failures.py
r x86-buildfail+env "$X86F OMEGA_NATIVE_X86_BAD_QEMU=/usr/bin/qemu-x86_64" python3 tests/native/x86/test_build_failures.py
r seeded "OMEGA_SEEDED_OMC=$L7/omc-2c82 OMEGA_SEED=$W/build/bootstrap/omc" python3 tests/seeded.py
r seeded-float "OMEGA_SEEDED_OMC=$L7/omc-2c82 OMEGA_SEED=$W/build/bootstrap/omc" python3 tests/seeded_float.py
r freest "OMEGA_SEED=$W/build/bootstrap/omc FREEST_CUDAPP_ROOT=$A/cudapp-dbb1" python3 tests/freest.py
printf '#!/bin/sh\nexec qemu-x86_64 -L /usr/x86_64-linux-gnu "$@"\n' >$A/qemu-x86-L && chmod +x $A/qemu-x86-L
r freest-x86 "OMEGA_SEED=$W/build/bootstrap/omc FREEST_CUDAPP_ROOT=$A/cudapp-dbb1 CC=x86_64-linux-gnu-gcc FREEST_RUNNER=$A/qemu-x86-L" python3 tests/freest.py
note ALLDONE
