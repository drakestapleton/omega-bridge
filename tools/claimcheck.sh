#!/bin/sh
# Release claims check (DRA-107). For every row of the claims table this looks up the cited
# document line and receipt line and streams them to tools/claimcheck.om, which judges them:
# each cited line must contain the row's expect text, every row needs a document citation,
# SUPPORTED rows need a receipt, and in tag mode every release gate receipt must exist and no
# row may be UNSUPPORTED.
# Usage: tools/claimcheck.sh [prep|tag] [TABLE]   (after tools/bootstrap.sh)
# Exit: 0 pass; 1 a BAD row; 2 usage; 3 tag mode with an open gate or UNSUPPORTED row;
# 4 malformed table or stream; 65 wrong seed compiler.
set -eu
cd "$(dirname "$0")/.."
root=$(pwd -P)
mode=${1:-prep}
table=${2:-evidence/release-v1/claims.tsv}
# The v1.0.0 release gates (DRA-104, DRA-105, DRA-106, DRA-103). Each must have one GATE row in
# the table; a missing row counts as an open gate. Changing this list is a reviewed edit here.
required='G1 G2 G3 G4'
case $mode in prep|tag) ;; *) echo 'usage: tools/claimcheck.sh [prep|tag] [TABLE]' >&2; exit 2 ;; esac
[ -f "$table" ] || { echo "claims table missing: $table" >&2; exit 2; }
omc=${OMEGA_SEED:-build/bootstrap/omc}
[ -f "$omc" ] || { echo 'seed missing: run tools/bootstrap.sh first' >&2; exit 2; }
[ "$(sha256sum "$omc" | cut -d' ' -f1)" = 191b776ef98821597c3e30655da6d680a9b66edbc9ceaca3c39c61ea6df098e9 ] || exit 65
mkdir -p build
"$omc" < tools/claimcheck.om > build/claimcheck.tmp
chmod +x build/claimcheck.tmp
mv build/claimcheck.tmp build/claimcheck
tab=$(printf '\t')
# Table shape: six non-empty fields per row (adjacent tabs would otherwise collapse), at least
# one claim row, gate ids unique, and a final newline.
awk -F "$tab" '
    /^#/ { next }
    {
        if (NF != 6) { printf "%s: line %d: %d fields, want 6\n", FILENAME, NR, NF > "/dev/stderr"; bad = 1; next }
        for (i = 1; i <= NF; i++) if ($i == "") { printf "%s: line %d: field %d empty\n", FILENAME, NR, i > "/dev/stderr"; bad = 1 }
        if ($1 !~ /^[A-Za-z0-9_.-]+$/) { printf "%s: line %d: id is not one token\n", FILENAME, NR > "/dev/stderr"; bad = 1 }
        if ($2 == "GATE") { if (seen[$1]++) { printf "%s: line %d: gate %s repeated\n", FILENAME, NR, $1 > "/dev/stderr"; bad = 1 } }
        else claims++
    }
    END {
        if (!claims) { printf "%s: no claim rows\n", FILENAME > "/dev/stderr"; bad = 1 }
        exit bad ? 4 : 0
    }' "$table"
[ "$(tail -c 1 "$table" | od -An -c | tr -d ' ')" = '\n' ] || { echo "$table: last line has no newline" >&2; exit 4; }
# inrepo PATH: 0 when PATH is a regular file inside the repository (relative, no .. component,
# and its resolved path, symlinks followed, still under the repository root).
inrepo() {
    case $1 in /*|..|../*|*/..|*/../*|'') return 1 ;; esac
    [ -f "$1" ] || return 1
    r=$(readlink -f -- "$1") || return 1
    case $r in "$root"/*) return 0 ;; *) return 1 ;; esac
}
# emit ID STATUS SIDE CITE EXPECT: one R record; found is 1 only when the cited file passes
# inrepo and has the cited line.
emit() {
    if [ "$4" = - ]; then
        printf 'R\t%s\t%s\t%s\t-\t-\t-\n' "$1" "$2" "$3"
        return
    fi
    p=${4%:*}
    n=${4##*:}
    f=0
    a=-
    case $n in
        ''|*[!0-9]*) ;;
        *)
            if [ "$p" != "$4" ] && inrepo "$p" && [ "$n" -ge 1 ] && [ "$(wc -l < "$p")" -ge "$n" ]; then
                f=1
                a=$(sed -n "${n}p" "$p")
            fi
            ;;
    esac
    printf 'R\t%s\t%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$f" "$5" "$a"
}
gates=
{
    printf 'M\t%s\n' "$mode"
    while IFS="$tab" read -r id st doc dexp cite cexp; do
        case $id in '#'*) continue ;; esac
        if [ "$st" = GATE ]; then
            if inrepo "$cite"; then f=1; else f=0; fi
            gates="$gates $id"
            printf 'G\t%s\t%s\t%s\n' "$id" "$f" "$cite"
            continue
        fi
        emit "$id" "$st" D "$doc" "$dexp"
        emit "$id" "$st" C "$cite" "$cexp"
    done < "$table"
    for g in $required; do
        case " $gates " in *" $g "*) ;; *) printf 'G\t%s\t0\t(no GATE row in the table)\n' "$g" ;; esac
    done
} | build/claimcheck
