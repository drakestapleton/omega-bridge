#!/bin/sh
# bridge106 (t_38ba341b) part 3, after the reviewer's MERGE_AFTER_FIX on #82 400be39e:
#  (a) a strict cubin comparison that replaces part 2's cubin-compare (that runner printed DIFF or
#      NOCOMMITTED but recorded rc=0 unconditionally): both file sets must be equal, there must be
#      exactly 16 files, every file byte-identical, and the exit status comes from those checks;
#      with a missing-file and a changed-file negative control that must fail;
#  (b) the local trial merge repeated with #82 at the reviewed head 400be39e.
# CPU only, reads the part-1/2 export in place, opens no device.
# Run as: flock -o ~/handoffs/hive/queen/pool-10-11.lock taskset -c 10,11 nice -n 10 sh delta3.sh OUTDIR
set -u
W=$HOME/work/hive/t_38ba341b
R=$W/run
O=${1:?usage: delta3.sh OUTDIR}
mkdir -p "$O"
export CUDA_VISIBLE_DEVICES= TMPDIR=$W/tmp
S=$O/SUMMARY
: > "$S"
FRESH=$R/cudapp/build/window-cubins
COMMITTED=$R/omega-bridge-78/evidence/device-window/L939-w3/cubins
EXPECT=16

# cmpdirs A B: rc 0 only if A and B hold the same file names, EXPECT of them, all byte-identical.
cmpdirs() {
  a=$1 b=$2 bad=0
  la=$(cd "$a" && ls -A | sort) lb=$(cd "$b" && ls -A | sort)
  na=$(printf '%s\n' "$la" | grep -c .) nb=$(printf '%s\n' "$lb" | grep -c .)
  echo "count fresh=$na committed=$nb expected=$EXPECT"
  [ "$na" -eq "$EXPECT" ] && [ "$nb" -eq "$EXPECT" ] || { echo "FAIL count"; bad=1; }
  if [ "$la" = "$lb" ]; then echo "names equal"; else
    echo "FAIL names differ:"; printf '%s\n' "$la" > "$O/.a"; printf '%s\n' "$lb" > "$O/.b"
    diff "$O/.a" "$O/.b"; bad=1
  fi
  for f in $la; do
    if [ ! -f "$b/$f" ]; then echo "MISSING-IN-COMMITTED $f"; bad=1
    elif cmp -s "$a/$f" "$b/$f"; then echo "SAME $f $(sha256sum < "$a/$f" | cut -c1-64)"
    else echo "DIFF $f fresh $(sha256sum < "$a/$f" | cut -c1-64) committed $(sha256sum < "$b/$f" | cut -c1-64)"; bad=1; fi
  done
  for f in $lb; do [ -f "$a/$f" ] || { echo "MISSING-IN-FRESH $f"; bad=1; }; done
  [ $bad -eq 0 ] && echo "CUBIN-COMPARE PASS" || echo "CUBIN-COMPARE FAIL"
  return $bad
}
step() { n=$1; shift; "$@" > "$O/$n.log" 2>&1; rc=$?; echo "$n rc=$rc last=$(tail -n 1 "$O/$n.log")" >> "$S"; }

step cubin-compare cmpdirs "$FRESH" "$COMMITTED"
# Negative controls on private copies (the fresh export and the committed tree stay untouched).
N=$W/art/negctl; mkdir -p "$N"
cp -a "$FRESH" "$N/missing"; first=$(ls "$N/missing" | sort | head -n 1); mv "$N/missing/$first" "$N/removed-$first"
step negctl-missing-file cmpdirs "$N/missing" "$COMMITTED"
cp -a "$FRESH" "$N/changed"; printf 'x' >> "$N/changed/matmul-16x16x8.cubin"
step negctl-changed-file cmpdirs "$N/changed" "$COMMITTED"
cp -a "$FRESH" "$N/extra"; printf 'x' > "$N/extra/unexpected.bin"
step negctl-extra-file cmpdirs "$N/extra" "$COMMITTED"

# (b) trial merge with #82 at the reviewed head 400be39e (generic identity, nothing pushed).
T=$W/trial3
step trial-merge sh -c '
set -u
T='"$T"'
[ -e "$T" ] && { echo "trial dir exists, refusing"; exit 1; }
git clone -q --filter=blob:none https://github.com/aien-dev/omega-bridge.git "$T" && cd "$T" || exit 1
git config user.name "audit trial"; git config user.email "trial@invalid"
git fetch -q origin "refs/heads/hive/*:refs/remotes/origin/hive/*"
echo "crumb $(sha256sum $HOME/.local/bin/crumb | cut -c1-16)"
echo "main $(git rev-parse origin/main)"
git checkout -q -b trial origin/main
for m in 07f276fc80c85217cf6c266b35527b2e13906081 6d5c0ddbf39c54346d33d1c7eb19ee9458621e6f d9791209a3c0b4b6893a7bcdd6ab9d761e232182 400be39ef47048ec71a4599b9fe1fc7839d5edb4; do
  echo "## merge $m"
  if git merge -q --no-edit "$m"; then echo "merge clean"; else
    u=$(git diff --name-only --diff-filter=U | tr "\n" " "); echo "conflicts: $u"
    for f in $u; do case $f in .crumb|*/.crumb) git checkout -q --theirs -- "$f"; git add -- "$f" ;; *) echo "NON-CRUMB CONFLICT $f"; exit 1 ;; esac; done
    git commit -q --no-edit; echo "resolved (crumb files only, incoming side)"
  fi
done
echo "## before compile"; crumb verify .; echo "rc=$?"
crumb compile . > /dev/null; git add -A; git commit -q -m "trial: crumb compile"
echo "## after compile ($(git diff --stat HEAD~1 | tail -n 1))"; crumb verify .; rc=$?; echo "rc=$rc"; exit $rc
'
