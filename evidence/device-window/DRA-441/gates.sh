#!/bin/sh
# DRA-441 fresh-clone gates for omega-bridge head $1 (I3, 2026-11-16). CPU only, no GPU,
# no spark-window. Run under the queen pool-2-3 lock (taskset -c 2,3).
# usage: sh DRA-441-gates.sh HEAD SRC_REPO WORKDIR
# v2: hold-pipe mutant (F1 negative control) added; v1 kept as DRA-441-gates-v1.sh
set -u
head=$1 src=$2 wd=$3
omc=$HOME/workspace/I3-omc/omc
want=34d611ca0415eab1728d3234911d90e74af17ba9ab0c581d559f48274d7ca6d3
[ ! -e "$wd" ] || { echo "workdir exists: $wd"; exit 2; }
mkdir -p "$wd"
st() { echo "GATE $1 rc=$2"; }
git clone -q --no-checkout "$src" "$wd/fc" && git -C "$wd/fc" checkout -q "$head"
st clone $?
cd "$wd/fc" || exit 2
echo "head $(git rev-parse HEAD)"
printf '%s  %s\n' "$want" "$omc" | sha256sum --check --strict; st omc-pin $?
mkdir -p build
"$omc" < tools/run-device-window.om > build/run-device-window; st compile-om $?
chmod +x build/run-device-window
sha256sum build/run-device-window
"$omc" < tests/device-window/race.om > build/race; st compile-race $?
chmod +x build/race
awk '{print} /^r = makedir sb 0 get sn 0 511$/{print "r = 0"}' tools/run-device-window.om > build/mutant.om
cmp -s tools/run-device-window.om build/mutant.om; [ $? = 1 ]; st mutant-differs $?
"$omc" < build/mutant.om > build/mutant; st compile-mutant $?
chmod +x build/mutant
grep -c '^c = dupfd int get g gClH 0 0$' tools/run-device-window.om | grep -qx 1; st hold-line-once $?
grep -v '^c = dupfd int get g gClH 0 0$' tools/run-device-window.om > build/mutant-hold.om
"$omc" < build/mutant-hold.om > build/mutant-hold; st compile-mutant-hold $?
chmod +x build/mutant-hold
sh -n tools/run-device-window.sh; st sh-syntax $?
python3 tests/device-window/compare.py tools/run-device-window.sh build/run-device-window "$wd/cmp" > "$wd/compare.log" 2>&1; st compare $?
tail -1 "$wd/compare.log"
python3 tests/device-window/compare.py tools/run-device-window.sh build/mutant "$wd/cmpmut" > "$wd/compare-mutant.log" 2>&1; rc=$?; st compare-mutant-expect-1 $rc
tail -1 "$wd/compare-mutant.log"
python3 tests/device-window/compare.py tools/run-device-window.sh build/mutant-hold "$wd/cmphold" > "$wd/compare-mutant-hold.log" 2>&1; st compare-mutant-hold-expect-1 $?
grep '^DIFF ' "$wd/compare-mutant-hold.log"; tail -1 "$wd/compare-mutant-hold.log"
build/race build/run-device-window "$wd/race-om" 100 > "$wd/race-om.log" 2>&1; st race-om $?
tail -2 "$wd/race-om.log"
build/race tools/run-device-window.sh "$wd/race-sh" 100 > "$wd/race-sh.log" 2>&1; st race-sh $?
tail -2 "$wd/race-sh.log"
build/race build/mutant "$wd/race-mut" 20 > "$wd/race-mut.log" 2>&1; st race-mutant-expect-1 $?
tail -2 "$wd/race-mut.log"
OMEGA_SOURCE=$HOME/git/omega-mv.git sh tools/bootstrap.sh > "$wd/bootstrap.log" 2>&1; st bootstrap $?
OMEGA_SEED=build/bootstrap/omc sh tools/test.sh > "$wd/test.log" 2>&1; st repo-test $?
tail -1 "$wd/test.log"
rm -rf "$wd/cmp" "$wd/cmpmut" "$wd/cmphold" "$wd/race-om" "$wd/race-sh" "$wd/race-mut"
sha256sum "$wd"/*.log
