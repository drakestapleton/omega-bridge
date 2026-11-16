#!/bin/sh
# DRA-441 fresh-clone gates for omega-bridge head $1 (I3, 2026-11-16). CPU only, no GPU,
# no spark-window. Hold the queen pool-2-3 lock while it runs; it pins itself to CPUs 2,3.
# usage: sh gates.sh HEAD SRC_REPO WORKDIR
# Every gate names the exit status it expects; the last line is GATES PASS or GATES FAIL
# (exit 0 or 1). The mutants are negative controls and must make their gate fail (rc 1).
set -u
[ "${DRA441_GATES_PINNED:-}" = 1 ] || DRA441_GATES_PINNED=1 exec taskset -c 2,3 sh "$0" "$@"
head=$1 src=$2 wd=$3
omc=$HOME/workspace/I3-omc/omc
want=34d611ca0415eab1728d3234911d90e74af17ba9ab0c581d559f48274d7ca6d3
[ ! -e "$wd" ] || { echo "workdir exists: $wd"; exit 2; }
mkdir -p "$wd"
bad=0
st() {
	if [ "$2" = "$3" ]; then echo "GATE $1 rc=$2 expect=$3 ok"
	else echo "GATE $1 rc=$2 expect=$3 WRONG"; bad=$((bad + 1)); fi
}
git clone -q --no-checkout "$src" "$wd/fc" && git -C "$wd/fc" checkout -q "$head"
st clone $? 0
cd "$wd/fc" || exit 2
echo "head $(git rev-parse HEAD)"
printf '%s  %s\n' "$want" "$omc" | sha256sum --check --strict; st omc-pin $? 0
mkdir -p build
"$omc" < tools/run-device-window.om > build/run-device-window; st compile-om $? 0
chmod +x build/run-device-window
sha256sum build/run-device-window
"$omc" < tests/device-window/race.om > build/race; st compile-race $? 0
chmod +x build/race
# mutant 1: evidence directory never created (makedir result forced to 0)
awk '{print} /^r = makedir sb 0 get sn 0 511$/{print "r = 0"}' tools/run-device-window.om > build/mutant.om
cmp -s tools/run-device-window.om build/mutant.om; st mutant-differs $? 1
"$omc" < build/mutant.om > build/mutant; st compile-mutant $? 0
chmod +x build/mutant
# mutant 2: rows do not hold the closer's hold pipe
grep -c '^c = dupfd int get g gClH 0 0$' tools/run-device-window.om | grep -qx 1; st hold-line-once $? 0
grep -v '^c = dupfd int get g gClH 0 0$' tools/run-device-window.om > build/mutant-hold.om
"$omc" < build/mutant-hold.om > build/mutant-hold; st compile-mutant-hold $? 0
chmod +x build/mutant-hold
# mutant 3: the closer takes a lost driver (no N, no X) as "nothing to close"
grep -c '^if eq v 88$' tools/run-device-window.om | grep -qx 1; st lost-line-once $? 0
sed 's/^if eq v 88$/if lt v 89/' tools/run-device-window.om > build/mutant-lost.om
cmp -s tools/run-device-window.om build/mutant-lost.om; st mutant-lost-differs $? 1
"$omc" < build/mutant-lost.om > build/mutant-lost; st compile-mutant-lost $? 0
chmod +x build/mutant-lost
sh -n tools/run-device-window.sh; st sh-syntax $? 0
python3 tests/device-window/compare.py tools/run-device-window.sh build/run-device-window "$wd/cmp" > "$wd/compare.log" 2>&1; st compare $? 0
tail -1 "$wd/compare.log"
python3 tests/device-window/compare.py tools/run-device-window.sh build/mutant "$wd/cmpmut" > "$wd/compare-mutant.log" 2>&1; st compare-mutant $? 1
tail -1 "$wd/compare-mutant.log"
python3 tests/device-window/compare.py tools/run-device-window.sh build/mutant-hold "$wd/cmphold" > "$wd/compare-mutant-hold.log" 2>&1; st compare-mutant-hold $? 1
grep '^DIFF ' "$wd/compare-mutant-hold.log"; tail -1 "$wd/compare-mutant-hold.log"
python3 tests/device-window/compare.py tools/run-device-window.sh build/mutant-lost "$wd/cmplost" > "$wd/compare-mutant-lost.log" 2>&1; st compare-mutant-lost $? 1
grep '^DIFF ' "$wd/compare-mutant-lost.log"; tail -1 "$wd/compare-mutant-lost.log"
build/race build/run-device-window "$wd/race-om" 100 > "$wd/race-om.log" 2>&1; st race-om $? 0
tail -2 "$wd/race-om.log"
build/race tools/run-device-window.sh "$wd/race-sh" 100 > "$wd/race-sh.log" 2>&1; st race-sh $? 0
tail -2 "$wd/race-sh.log"
build/race build/mutant "$wd/race-mut" 20 > "$wd/race-mut.log" 2>&1; st race-mutant $? 1
tail -2 "$wd/race-mut.log"
OMEGA_SOURCE=$HOME/git/omega-mv.git sh tools/bootstrap.sh > "$wd/bootstrap.log" 2>&1; st bootstrap $? 0
OMEGA_SEED=build/bootstrap/omc sh tools/test.sh > "$wd/test.log" 2>&1; st repo-test $? 0
tail -1 "$wd/test.log"
rm -rf "$wd/cmp" "$wd/cmpmut" "$wd/cmphold" "$wd/cmplost" "$wd/race-om" "$wd/race-sh" "$wd/race-mut"
sha256sum "$wd"/*.log
if [ "$bad" = 0 ]; then echo "GATES PASS"; exit 0; fi
echo "GATES FAIL wrong=$bad"
exit 1
