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
seed=${OMEGA_SEED:-build/bootstrap/omc}
case $seed in /*) ;; *) seed=$(pwd)/$seed ;; esac
ok() { echo "PASS $1"; }
no() { echo "FAIL $1"; [ -z "${2:-}" ] || printf '%s\n' "$2" | sed 's/^/  | /'; fails=$((fails + 1)); }
# check NAME WANT_RC WANT_LINE TABLE MODE [ROOT [SEED]]: run the check, compare rc and one line.
check() {
    name=$1; want=$2; text=$3; table=$4; mode=$5; root=${6:-.}; s=${7:-$seed}
    cases=$((cases + 1))
    set +e
    out=$(OMEGA_SEED="$s" sh "$root/tools/claimcheck.sh" "$mode" "$table" 2>&1)
    rc=$?
    set -e
    if [ "$rc" = "$want" ] && printf '%s\n' "$out" | grep -q -x -F -- "$text"; then
        ok "$name (rc=$rc: $text)"
    else
        no "$name: want rc=$want and line '$text', got rc=$rc" "$out"
    fi
}
# judge NAME STREAM: the compiled judge must refuse a malformed stream with rc 4 and no output.
judge() {
    cases=$((cases + 1))
    set +e
    out=$(printf "$2" | build/claimcheck 2>&1)
    rc=$?
    set -e
    if [ "$rc" = 4 ] && [ -z "$out" ]; then ok "$1 (rc=4, no output)"; else no "$1: rc=$rc" "$out"; fi
}
good=$F/table.tsv
pass='CLAIMCHECK PASS rows=3 checked=4 not_run=1 unsupported=0 external=1 fixed=0 gates=4 gates_open=0'
mk() { sed "$2" $good > "$W/$1.tsv"; }
mk expect "s#receipt.log:2${tab}PASS 7 of 7#receipt.log:2${tab}PASS 8 of 7#"
mk docline "s#doc.md:1${tab}alpha claim#doc.md:2${tab}alpha claim#"
mk pastend "s#receipt.log:2#receipt.log:4#"
mk missing "s#receipt.log:2#nonexistent.log:2#"
mk nocite "s#${tab}tests/fixtures/claimcheck/receipt.log:2${tab}PASS 7 of 7#${tab}-${tab}-#"
mk nodoc "s#${tab}tests/fixtures/claimcheck/doc.md:1${tab}alpha claim${tab}#${tab}-${tab}-${tab}#"
mk dashexpect "s#${tab}PASS 7 of 7\$#${tab}-#"
mk status "s#^C1${tab}SUPPORTED#C1${tab}PROVEN#"
mk unsup "s#^C3${tab}EXTERNAL#C3${tab}UNSUPPORTED#"
mk gate "s#^\(G1.*\)gate.txt#\1gate-absent.txt#"
mk gatedir "s#^\(G1.*\)tests/fixtures/claimcheck/gate.txt#\1tests/fixtures/claimcheck#"
mk gateabs "s#^\(G1.*\)tests/fixtures/claimcheck/gate.txt#\1/bin/sh#"
mk gatetrav "s#^\(G1.*\)tests/fixtures/claimcheck/gate.txt#\1tests/../tests/fixtures/claimcheck/gate.txt#"
mk gatemissingrow "/^G4${tab}/d"
mk gaterepeat "s#^G2${tab}#G1${tab}#"
# One row whose id names all four gates must not satisfy the four required gates.
{ grep -v '^G[0-9]' $good; printf 'G1 G2 G3 G4\tGATE\t-\t-\ttests/fixtures/claimcheck/gate.txt\t-\n'; } > $W/gatecombined.tsv
mk escape "s#tests/fixtures/claimcheck/receipt.log:2#../tests/fixtures/claimcheck/receipt.log:2#"
mk nonnum "s#receipt.log:2#receipt.log:x2#"
mk emptyfield "s#${tab}alpha claim${tab}#${tab}${tab}#"
mk noclaims "/^C[0-9]/d"
printf 'R\tbroken\n' > $W/malformed.tsv
head -c -1 $good > $W/unterminated.tsv
# A receipt symlink that leaves the repository (to a temporary file outside it).
outside=$(mktemp)
trap 'rm -f "$outside"' EXIT
if printf 'PASS 7 of 7\n' > "$outside"; then
    ln -sf "$outside" $W/outside-link
    mk symlink "s#tests/fixtures/claimcheck/receipt.log:2#$W/outside-link:1#"
fi
ln -sf ../../tests/fixtures/claimcheck/receipt.log $W/inside-link
mk symlinkin "s#tests/fixtures/claimcheck/receipt.log:2#$W/inside-link:2#"

check good-prep 0 "$pass" $good prep
check good-tag 0 'TAG-READY yes' $good tag
check receipt-text-mismatch 1 'BAD C1 C mismatch' $W/expect.tsv prep
check document-line-moved 1 'BAD C1 D mismatch' $W/docline.tsv prep
check receipt-line-past-end 1 'BAD C1 C missing' $W/pastend.tsv prep
check receipt-file-missing 1 'BAD C1 C missing' $W/missing.tsv prep
check supported-without-receipt 1 'BAD C1 C nocite' $W/nocite.tsv prep
check row-without-document 1 'BAD C1 D nodoc' $W/nodoc.tsv prep
check cited-dash-expect 1 'BAD C1 C noexpect' $W/dashexpect.tsv prep
check unknown-status 1 'BAD C1 D status' $W/status.tsv prep
check path-escape-refused 1 'BAD C1 C missing' $W/escape.tsv prep
check non-numeric-line 1 'BAD C1 C missing' $W/nonnum.tsv prep
check symlink-inside-accepted 0 "$pass" $W/symlinkin.tsv prep
if [ -f $W/symlink.tsv ]; then
    check symlink-outside-refused 1 'BAD C1 C missing' $W/symlink.tsv prep
else
    cases=$((cases + 1)); no 'symlink-outside-refused: could not create the outside fixture'
fi
check unsupported-prep 0 'TAG-READY no' $W/unsup.tsv prep
check unsupported-tag 3 'TAG-READY no' $W/unsup.tsv tag
check gate-open-tag 3 'GATE-OPEN G1 tests/fixtures/claimcheck/gate-absent.txt' $W/gate.tsv tag
check gate-directory-refused 3 'GATE-OPEN G1 tests/fixtures/claimcheck' $W/gatedir.tsv tag
check gate-absolute-refused 3 'GATE-OPEN G1 /bin/sh' $W/gateabs.tsv tag
check gate-traversal-refused 3 'GATE-OPEN G1 tests/../tests/fixtures/claimcheck/gate.txt' $W/gatetrav.tsv tag
check required-gate-row-absent 3 'GATE-OPEN G4 (no GATE row in the table)' $W/gatemissingrow.tsv tag
check gate-id-repeated 4 "$W/gaterepeat.tsv: line 6: gate G1 repeated" $W/gaterepeat.tsv prep
check gate-id-combined 4 "$W/gatecombined.tsv: line 5: id is not one token" $W/gatecombined.tsv tag
check malformed-table 4 "$W/malformed.tsv: line 1: 2 fields, want 6" $W/malformed.tsv prep
check empty-field 4 "$W/emptyfield.tsv: line 2: field 4 empty" $W/emptyfield.tsv prep
check no-claim-rows 4 "$W/noclaims.tsv: no claim rows" $W/noclaims.tsv prep
check unterminated-table 4 "$W/unterminated.tsv: last line has no newline" $W/unterminated.tsv tag
# Seed forms: absolute (Portable CI), relative to the repository root, and unset.
mkdir -p $W/seed
cp "$seed" $W/seed/omc
check seed-absolute 0 "$pass" $good prep . "$(pwd)/$W/seed/omc"
check seed-relative 0 "$pass" $good prep . "$W/seed/omc"
cases=$((cases + 1))
set +e
out=$(env -u OMEGA_SEED sh tools/claimcheck.sh prep $good 2>&1)
rc=$?
set -e
if [ -f build/bootstrap/omc ]; then want=0; line=$pass; else want=2; line='seed missing: run tools/bootstrap.sh first'; fi
if [ "$rc" = "$want" ] && printf '%s\n' "$out" | grep -q -x -F -- "$line"; then ok "seed-unset (rc=$rc: $line)"; else no "seed-unset: rc=$rc" "$out"; fi
# The compiled judge accepts a well-formed stream (so the refusals below are not trivial) ...
cases=$((cases + 1))
set +e
out=$(printf 'M\ttag\nR\tC1\tSUPPORTED\tD\t1\tx\tax\nR\tC1\tSUPPORTED\tC\t1\ty\tyy\nG\tG1\t1\tp\n' | build/claimcheck 2>&1)
rc=$?
set -e
if [ "$rc" = 0 ] && printf '%s\n' "$out" | grep -q -x -F 'TAG-READY yes'; then ok 'judge-well-formed-stream (rc=0: TAG-READY yes)'; else no "judge-well-formed-stream: rc=$rc" "$out"; fi
# ... and refuses malformed streams on its own.
judge judge-no-mode 'R\tx\n'
judge judge-mode-repeated 'M\tprep\nM\ttag\nR\tC1\tEXTERNAL\tD\t1\tx\tx\nR\tC1\tEXTERNAL\tC\t-\t-\t-\n'
judge judge-mode-unknown 'M\tgarbage\nR\tC1\tEXTERNAL\tD\t1\tx\tx\nR\tC1\tEXTERNAL\tC\t-\t-\t-\n'
judge judge-mode-missing 'M\nR\tC1\tEXTERNAL\tD\t1\tx\tx\nR\tC1\tEXTERNAL\tC\t-\t-\t-\n'
judge judge-short-record 'M\tprep\nR\tC1\tEXTERNAL\tD\t1\tx\tx\nR\tC1\tEXTERNAL\tC\t-\t-\t-\nR\n'
judge judge-unknown-side 'M\ttag\nR\tC1\tSUPPORTED\tZ\t1\tx\tx\n'
judge judge-unknown-found 'M\ttag\nR\tC1\tSUPPORTED\tD\t2\tx\tx\n'
judge judge-short-gate 'M\ttag\nR\tC1\tEXTERNAL\tD\t1\tx\tx\nR\tC1\tEXTERNAL\tC\t-\t-\t-\nG\tG1\n'
judge judge-no-claim-rows 'M\ttag\nG\tG1\t1\tp\n'
judge judge-unterminated 'M\tprep\nR\tC1\tEXTERNAL\tD\t1\tx\tx\nR\tC1\tEXTERNAL\tC\t-\t-\t-'
judge judge-document-without-receipt 'M\ttag\nR\tC1\tSUPPORTED\tD\t1\tx\tx\n'
judge judge-receipt-without-document 'M\ttag\nR\tC1\tSUPPORTED\tC\t1\tx\tx\n'
judge judge-receipt-other-id 'M\ttag\nR\tC1\tSUPPORTED\tD\t1\tx\tx\nR\tC2\tSUPPORTED\tC\t1\tx\tx\n'
judge judge-gate-inside-pair 'M\ttag\nR\tC1\tSUPPORTED\tD\t1\tx\tx\nG\tG1\t1\tp\nR\tC1\tSUPPORTED\tC\t1\tx\tx\n'
# Judge mutant: a substring test that always succeeds must let the mismatch through, which shows
# the decision is made by claimcheck.om and not by the shell.
M=$W/mutant
mkdir -p "$M/tools" "$M/tests/fixtures/claimcheck" "$M/build"
cp tools/claimcheck.sh "$M/tools/"
cp $F/doc.md $F/receipt.log $F/gate.txt "$M/tests/fixtures/claimcheck/"
sed 's/^if has 5 6$/if ge get fl 6 0/' tools/claimcheck.om > "$M/tools/claimcheck.om"
if cmp -s tools/claimcheck.om "$M/tools/claimcheck.om"; then
    cases=$((cases + 1)); no 'judge-mutant: mutation did not apply'
else
    check judge-mutant-accepts-mismatch 0 "$pass" "$(pwd)/$W/expect.tsv" prep "$M"
fi
printf 'claimcheck cases=%s failures=%s RC=%s\n' "$cases" "$fails" "$([ "$fails" = 0 ] && echo 0 || echo 1)"
[ "$fails" = 0 ]
