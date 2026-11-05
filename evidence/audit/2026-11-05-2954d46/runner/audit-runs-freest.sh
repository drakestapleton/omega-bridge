#!/bin/sh
# DRA-106 supplement to audit-runs2.sh, same clone and out dir: tests/freest.py with the full
# portable.yml job env (OMEGA_SEEDED_OMC is exported job-wide there through GITHUB_ENV).
set -u
A=/tmp/sweep/A106b
O=$A/out
W=$A/omega-bridge
L7=/tmp/sweep/L7
ZIGD=$HOME/.local/opt/zig-linux-aarch64-0.13.0
GOD=$HOME/.local/opt/go1.27.3/bin
BPATH=$ZIGD:$GOD:$HOME/.cargo/bin:/usr/local/bin:/usr/bin:/bin
RC=$O/rc.tsv
note() { echo "$(date -u +%FT%TZ) $*" >>$O/run.log; }
r() {
  n=$1 e=$2; shift 2
  s=$(date +%s); note "start $n"
  (cd $W && env -i HOME=$HOME PATH=$BPATH GOCACHE=$A/gocache LANG=C.UTF-8 $e \
     nice -n 19 taskset -c 0-4,15-19 "$@") >$O/$n.log 2>&1
  rc=$?; printf '%s\t%s\t%s\t%s\t%s\n' "$n" "$rc" "$(( $(date +%s) - s ))" "$e" "$*" >>$RC
  note "end $n rc=$rc"
}
CI="OMEGA_SEED=$W/build/bootstrap/omc OMEGA_SEEDED_OMC=$L7/omc-2c82 FREEST_CUDAPP_ROOT=$A/cudapp-dbb1"
r freest+seeded "$CI" python3 tests/freest.py
r freest-x86+seeded "$CI CC=x86_64-linux-gnu-gcc FREEST_RUNNER=$A/qemu-x86-L" python3 tests/freest.py
note ALLDONE2B
