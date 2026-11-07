#!/bin/sh
# bridge106 (t_38ba341b) part 3: crumb state of each PR head and of a local trial merge
# main + #78 + #79 + #81 + #82 (merge order of the PR numbers' dependency: none; root .crumb
# conflicts resolved by taking either side, then crumb compile). Nothing is pushed.
# Run as: sh crumbs.sh OUTFILE
set -u
W=$HOME/work/hive/t_38ba341b
O=${1:?usage: crumbs.sh OUTFILE}
T=$W/trial
{
echo "# $(date -u +%FT%TZ) crumb $(sha256sum $HOME/.local/bin/crumb | cut -c1-16) (installed; omega-bridge has no crumb.lock)"
for p in 78 79 81; do
  d=$W/run/omega-bridge-$p
  echo "## #$p head $(git -C $d rev-parse HEAD)"
  (cd $d && crumb verify .; echo "rc=$?")
done
[ -e "$T" ] && { echo "trial dir exists, refusing"; exit 1; }
git clone -q --filter=blob:none https://github.com/aien-dev/omega-bridge.git "$T"
cd "$T"
git config user.name "Drake Stapleton"; git config user.email "213298340+drakestapleton@users.noreply.github.com"
git fetch -q origin 'refs/heads/hive/*:refs/remotes/origin/hive/*'
echo "## main $(git rev-parse origin/main)"
crumb verify .; echo "rc=$?"
echo "## #82 head $(git rev-parse origin/hive/dra-106-audit-d8174edd)"
git checkout -q origin/hive/dra-106-audit-d8174edd; crumb verify .; echo "rc=$?"
git checkout -q -b trial origin/main
for b in dra-105-window-script dra-104-x86-runbook dra-103-attach-recheck dra-106-audit-d8174edd; do
  echo "## merge origin/hive/$b $(git rev-parse origin/hive/$b)"
  if git merge -q --no-edit origin/hive/$b; then echo "merge clean"; else
    echo "conflicts: $(git diff --name-only --diff-filter=U | tr '\n' ' ')"
    for f in $(git diff --name-only --diff-filter=U); do
      case $f in *.crumb|.crumb) git checkout -q --theirs -- "$f"; git add -- "$f" ;; *) echo "NON-CRUMB CONFLICT $f"; exit 1 ;; esac
    done
    git commit -q --no-edit; echo "resolved (crumb files only, taking the incoming side)"
  fi
done
echo "## trial tree before compile"
crumb verify .; echo "rc=$?"
crumb compile . > /dev/null; git add -A; git commit -q -m "trial: crumb compile"
echo "## trial tree after crumb compile ($(git diff --stat HEAD~1 | tail -n 1))"
crumb verify .; echo "rc=$?"
echo "## files changed by the stack vs main (non-evidence)"
git diff --stat origin/main HEAD -- . ':!evidence' | tail -n 30
} > "$O" 2>&1
