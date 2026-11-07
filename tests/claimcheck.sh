#!/bin/sh
# Controls for the release claims check (tools/claimcheck.sh, judge tools/claimcheck.om) on a
# fixed fixture table, independent of the real claims table (DRA-107). Needs the bootstrap seed.
set -eu
cd "$(dirname "$0")/.."
F=tests/fixtures/claimcheck
W=build/claimcheck-tests
mkdir -p "$W"
tab=$(printf '\t')
fails=0
cases=0
# check NAME WANT_RC WANT_TEXT TABLE MODE [ROOT]: run the check, compare rc and one output line.
check() {
    name=$1; want=$2; text=$3; table=$4; mode=$5; root=${6:-.}
    cases=$((cases + 1))
    set +e
    out=$(OMEGA_SEED="$seed" sh "$root/tools/claimcheck.sh" "$mode" "$table" 2>&1)
    rc=$?
    set -e
    if [ "$rc" = "$want" ] && printf '%s\n' "$out" | grep -q -x -F -- "$text"; then
        echo "PASS $name (rc=$rc: $text)"
    else
        echo "FAIL $name: want rc=$want and line '$text', got rc=$rc"
        printf '%s\n' "$out" | sed 's/^/  | /'
        fails=$((fails + 1))
    fi
}
seed=${OMEGA_SEED:-build/bootstrap/omc}
case $seed in /*) ;; *) seed=$(pwd)/$seed ;; esac
good=$F/table.tsv
sed "s#receipt.log:2${tab}PASS 7 of 7#receipt.log:2${tab}PASS 8 of 7#" $good > $W/expect.tsv
sed "s#doc.md:1${tab}alpha claim#doc.md:2${tab}alpha claim#" $good > $W/docline.tsv
sed "s#receipt.log:2#receipt.log:4#" $good > $W/pastend.tsv
sed "s#receipt.log:2#nonexistent.log:2#" $good > $W/missing.tsv
sed "s#${tab}tests/fixtures/claimcheck/receipt.log:2${tab}PASS 7 of 7#${tab}-${tab}-#" $good > $W/nocite.tsv
sed "s#^C1${tab}SUPPORTED#C1${tab}PROVEN#" $good > $W/status.tsv
sed "s#^C3${tab}EXTERNAL#C3${tab}UNSUPPORTED#" $good > $W/unsup.tsv
sed "s#gate.txt#gate-absent.txt#" $good > $W/gate.tsv
sed "s#tests/fixtures/claimcheck/receipt.log:2#../tests/fixtures/claimcheck/receipt.log:2#" $good > $W/escape.tsv
sed "s#receipt.log:2#receipt.log:x2#" $good > $W/nonnum.tsv
printf 'R\tbroken\n' > $W/malformed.tsv
check good-prep 0 'CLAIMCHECK PASS rows=3 checked=4 not_run=1 unsupported=0 external=1 fixed=0 gates=1 gates_open=0' $good prep
check good-tag 0 'TAG-READY yes' $good tag
check receipt-text-mismatch 1 'BAD C1 C mismatch' $W/expect.tsv prep
check document-line-moved 1 'BAD C1 D mismatch' $W/docline.tsv prep
check receipt-line-past-end 1 'BAD C1 C missing' $W/pastend.tsv prep
check receipt-file-missing 1 'BAD C1 C missing' $W/missing.tsv prep
check supported-without-receipt 1 'BAD C1 C nocite' $W/nocite.tsv prep
check unknown-status 1 'BAD C1 D status' $W/status.tsv prep
check path-escape-refused 1 'BAD C1 C missing' $W/escape.tsv prep
check non-numeric-line 1 'BAD C1 C missing' $W/nonnum.tsv prep
check unsupported-prep 0 'TAG-READY no' $W/unsup.tsv prep
check unsupported-tag 3 'TAG-READY no' $W/unsup.tsv tag
check gate-open-tag 3 'GATE-OPEN G1 tests/fixtures/claimcheck/gate-absent.txt' $W/gate.tsv tag
check malformed-table 4 "$W/malformed.tsv: line 1: 2 fields, want 6" $W/malformed.tsv prep
cases=$((cases + 1))
set +e
out=$(printf 'R\tx\n' | build/claimcheck 2>&1)
rc=$?
set -e
if [ "$rc" = 4 ] && [ -z "$out" ]; then
    echo 'PASS judge-refuses-stream-without-mode (rc=4, no output)'
else
    echo "FAIL judge-refuses-stream-without-mode: rc=$rc out=$out"
    fails=$((fails + 1))
fi
# Judge mutant: a substring test that always succeeds must let the mismatch through, which shows
# the decision is made by claimcheck.om and not by the shell.
M=$W/mutant
mkdir -p "$M/tools" "$M/tests/fixtures/claimcheck" "$M/build"
cp tools/claimcheck.sh "$M/tools/"
cp $F/doc.md $F/receipt.log $F/gate.txt "$M/tests/fixtures/claimcheck/"
sed 's/^if has 5 6$/if ge get fl 6 0/' tools/claimcheck.om > "$M/tools/claimcheck.om"
if cmp -s tools/claimcheck.om "$M/tools/claimcheck.om"; then
    echo 'FAIL judge-mutant: mutation did not apply'
    fails=$((fails + 1))
else
    check judge-mutant-accepts-mismatch 0 'CLAIMCHECK PASS rows=3 checked=4 not_run=1 unsupported=0 external=1 fixed=0 gates=1 gates_open=0' "$(pwd)/$W/expect.tsv" prep "$M"
fi
printf 'claimcheck cases=%s failures=%s RC=%s\n' "$cases" "$fails" "$([ "$fails" = 0 ] && echo 0 || echo 1)"
[ "$fails" = 0 ]
