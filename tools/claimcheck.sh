#!/bin/sh
# Release claims check (DRA-107). For every row of the claims table this looks up the cited
# document line and receipt line and streams them to tools/claimcheck.om, which judges them:
# each cited line must contain the row's expect text, SUPPORTED rows need a receipt, and in
# tag mode every release gate receipt must exist and no row may be UNSUPPORTED.
# Usage: tools/claimcheck.sh [prep|tag] [TABLE]   (after tools/bootstrap.sh)
# Exit: 0 pass; 1 a BAD row; 2 usage; 3 tag mode with an open gate or UNSUPPORTED row;
# 4 malformed table or stream; 65 wrong seed compiler.
set -eu
cd "$(dirname "$0")/.."
mode=${1:-prep}
table=${2:-evidence/release-v1/claims.tsv}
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
awk -F "$tab" '!/^#/ && NF && NF != 6 { printf "%s: line %d: %d fields, want 6\n", FILENAME, NR, NF > "/dev/stderr"; bad = 1 } END { exit bad ? 4 : 0 }' "$table"
# emit ID STATUS SIDE CITE EXPECT: one R record; found is 1 only for a repository-relative
# file that has the cited line.
emit() {
    if [ "$4" = - ]; then
        printf 'R\t%s\t%s\t%s\t-\t-\t-\n' "$1" "$2" "$3"
        return
    fi
    p=${4%:*}
    n=${4##*:}
    f=0
    a=-
    case $p in
        /*|*..*) ;;
        *)
            case $n in
                ''|*[!0-9]*) ;;
                *)
                    if [ -f "$p" ] && [ "$n" -ge 1 ] && [ "$(wc -l < "$p")" -ge "$n" ]; then
                        f=1
                        a=$(sed -n "${n}p" "$p")
                    fi
                    ;;
            esac
            ;;
    esac
    printf 'R\t%s\t%s\t%s\t%s\t%s\t%s\n' "$1" "$2" "$3" "$f" "$5" "$a"
}
{
    printf 'M\t%s\n' "$mode"
    while IFS="$tab" read -r id st doc dexp cite cexp; do
        case $id in ''|'#'*) continue ;; esac
        if [ "$st" = GATE ]; then
            if [ -e "$cite" ]; then f=1; else f=0; fi
            printf 'G\t%s\t%s\t%s\n' "$id" "$f" "$cite"
            continue
        fi
        emit "$id" "$st" D "$doc" "$dexp"
        emit "$id" "$st" C "$cite" "$cexp"
    done < "$table"
} | build/claimcheck
