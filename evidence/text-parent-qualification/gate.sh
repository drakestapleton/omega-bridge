#!/usr/bin/env bash
# L555 parent qualification runner (bay 2, t_93b414c3 run 343). Run under a queen CPU pool flock.
# Work clone: probe + 17 emitter mutants + seeded suites + cabi gate + seeded_next + emitter delta.
# Clean clone of the same commit (no untracked files): bootstrap, build, tools/test.sh.
# Usage: gate.sh HEAD_SHA EVIDENCE_DIR (HEAD_SHA must be the work clone's HEAD with no tracked changes).
set -uo pipefail
W=/home/drakestapleton/.hermes/kanban/boards/aien-hive/workspaces/t_93b414c3
REPO=$W/omega-bridge
HEAD=$1
EV=$2
SEEDED_SRC=/home/drakestapleton/workspace/omega-mcp/build/omc
MV=/home/drakestapleton/.radicle/storage/z6do9WDBhuSnvopDkgFdFr1yWA62
export OMEGA_SOURCE=/home/drakestapleton/workspace/omega
export OMEGA_SEED=$REPO/build/bootstrap/omc
mkdir -p "$EV"
step() { local name=$1; shift; local t0=$(date +%s); "$@" > "$EV/$name.log" 2>&1; local rc=$?; echo "$name rc=$rc secs=$(( $(date +%s) - t0 ))" | tee -a "$EV/steps.txt"; return 0; }

cd "$REPO"
{
  echo "pool=$POOL cores=$CORES host=$(hostname) start=$(date -u +%FT%TZ)"
  echo "head=$(git rev-parse HEAD) want=$HEAD"
  echo "tracked_changes=$(git status --porcelain --untracked-files=no | wc -l)"
  git rev-parse HEAD:src/toc.om
  sha256sum src/toc.om
} > "$EV/meta.txt"
[ "$(git rev-parse HEAD)" = "$HEAD" ] && [ -z "$(git status --porcelain --untracked-files=no)" ] || { echo "wrong head or tracked changes" >> "$EV/meta.txt"; exit 2; }
: > "$EV/steps.txt"

# Pins
mkdir -p "$W/pins"
cp "$SEEDED_SRC" "$W/pins/omc-seeded"; chmod +x "$W/pins/omc-seeded"
export OMEGA_SEEDED_OMC=$W/pins/omc-seeded
git -C "$MV" show 7e93ca8e:seed/omc/omc.om > "$W/pins/next-omc.om"
"$OMEGA_SEEDED_OMC" < "$W/pins/next-omc.om" > "$W/pins/omc-next"; chmod +x "$W/pins/omc-next"
export OMEGA_SEEDED_NEXT_OMC=$W/pins/omc-next
sha256sum "$W/pins/omc-seeded" "$W/pins/next-omc.om" "$W/pins/omc-next" > "$EV/pins.sha256"

# Work clone: seed, emitter, probe
step bootstrap tools/bootstrap.sh
step build tools/build.sh
sha256sum build/bootstrap/omc src/toc.om build/bridge >> "$EV/pins.sha256"
rm -rf "$EV/probe"; step probe env PROBE_JOBS=$JOBS python3 evidence/text-parent-qualification/probe.py "$EV/probe"

# Emitter mutants compiled by the pinned seed from mutated copies of src/toc.om
python3 - "$EV" <<'EOF' > "$EV/mutants-build.log" 2>&1
import hashlib, pathlib, subprocess, sys
ev = pathlib.Path(sys.argv[1]); md = ev / 'mutants'; md.mkdir(exist_ok=True)
t = pathlib.Path('src/toc.om').read_text()
M = [('pool-bound-off-by-one', 'u = get textuse 0\nif ge u 32768\nfail 14', 'u = get textuse 0\nif gt u 32768\nfail 14'),
     ('table-bound-9', 'if ge i 8\nfail 14\nend\nput g_off i get ts 0\nput g_nl i get tl 0\nput g_ty i 2', 'if ge i 9\nfail 14\nend\nput g_off i get ts 0\nput g_nl i get tl 0\nput g_ty i 2'),
     ('text-writable', 'if eq get g_ro sub a 32 1\nfail 20', 'if eq get g_ro sub a 32 2\nfail 20'),
     ('after-quote-check', 'if gt get src get cur 0 32\nfail 22', 'if gt get src get cur 0 255\nfail 22'),
     ('tab-escape', 'b = uchar 9', 'b = uchar 32'),
     ('raw-lf-accepted', 'b = get src get cur 0\nif eq b 10\nfail 22\nend\nif eq b 34', 'b = get src get cur 0\nif eq b 34'),
     ('note-tokenized', 'if and eq isw 1702129518 1 eq get abmode 0 0\nskipline', 'if and eq isw 1702129518 1 eq get abmode 0 7\nskipline'),
     ('c-storage-writable', 'text z129 "static const uint8_t "', 'text z129 "static uint8_t "'),
     ('py-view-length-unchecked', '(edit==2 and type(p) is bytes)) and len(p)==n', '(edit==2 and type(p) is bytes)) and len(p)>=0'),
     ('trailing-token-ignored', 'if and ne get tk 0 3 ne get tk 0 0\nfail 16\nend\nend\n\nfn namescan', 'if and ne get tk 0 3 eq get tk 0 99\nfail 16\nend\nend\n\nfn namescan'),
     ('fn-global-dup-unchecked', 'if ne glob_of 99\nfail 10\nend\nend\nif eq rec 1', 'if eq glob_of 4242\nfail 10\nend\nend\nif eq rec 1'),
     ('empty-index-sentinel', 'always sized.\nif and eq get nk i 1 or ge a 32 ne alen a 0', 'always sized.\nif and eq get nk i 1 ne alen a 0'),
     ('put-index-unchecked', 'put as for get.\nif and eq get nk i 1 or ge a 32 ne alen a 0', 'put as for get.\nif and eq get nk i 1 eq a 999'),
     ('seed-keywords-ignored', 'if eq m 1\nret 1\nend\nend\nend\ni = add i 1', 'if eq m 9\nret 1\nend\nend\nend\ni = add i 1'),
     ('param-dup-unchecked', 'if or eq param_dup ix 1 ne glob_of 99', 'if or eq param_dup ix 9 ne glob_of 99'),
     ('param-fn-sweep-skipped', 'namescan\nparam_fn_sweep\n', 'namescan\n'),
     ('keyword-locals-allowed', 'refuse 16.\nif eq seedkw 1\nfail 16', 'refuse 16.\nif eq seedkw 9\nfail 16')]
for name, old, new in M:
    assert t.count(old) == 1, name
    s = t.replace(old, new); assert s != t
    (md / f'{name}.om').write_text(s)
    r = subprocess.run(['build/bootstrap/omc'], input=s.encode(), capture_output=True)
    assert r.returncode == 0 and r.stdout[:4] == b'\x7fELF', (name, r.returncode, r.stderr[:200])
    e = md / f'{name}.emitter'; e.write_bytes(r.stdout); e.chmod(0o755)
    print(name, 'src', hashlib.sha256(s.encode()).hexdigest(), 'emitter', hashlib.sha256(r.stdout).hexdigest())
print('MUTANTS BUILT', len(M))
EOF
echo "mutants-build rc=$?" | tee -a "$EV/steps.txt"
for e in "$EV"/mutants/*.emitter; do
  n=$(basename "$e" .emitter)
  step "mutant-$n" env PROBE_JOBS=$JOBS PROBE_MODE="$n" PROBE_EMITTER="$e" python3 evidence/text-parent-qualification/probe.py "$EV/probe"
done

# Seeded suites, cabi gate, seeded_next (work clone, same toc/bridge)
for s in seeded seeded_float seeded_views seeded_runtime_views freest_views freest seeded_next; do
  step "suite-$s" python3 tests/$s.py
done
step cabi-gate sh -c 'cat tests/cabi/proc.om tests/cabi/gate.om | "$OMEGA_SEEDED_OMC" > build/cabi-gate && chmod +x build/cabi-gate && build/cabi-gate'

# Delta against the immutable L551 source: old emitter built by the seed from e9511dbd's toc.om
git show e9511dbde3530089ace29d6ad1b5176a2c4ed2b2:src/toc.om | build/bootstrap/omc > "$EV/l551-bridge" && chmod +x "$EV/l551-bridge"
sha256sum "$EV/l551-bridge" >> "$EV/pins.sha256"
step emitdiff python3 evidence/text-parent-qualification/emitdiff.py "$EV/l551-bridge" build/bridge "$EV/emitdiff.json"

# Clean clone replay + full install suite
R=$W/replay
rm -rf "$R"; git init -q "$R"
git -C "$R" fetch -q "$REPO" "$HEAD:refs/heads/replay"
git -C "$R" checkout -q replay
echo "replay head=$(git -C "$R" rev-parse HEAD) untracked=$(git -C "$R" status --porcelain | wc -l)" >> "$EV/meta.txt"
( cd "$R" && step replay-bootstrap tools/bootstrap.sh && step replay-test tools/test.sh )
sha256sum "$R/build/bootstrap/omc" "$R/src/toc.om" "$R/build/bridge" > "$EV/replay.sha256"
echo "end=$(date -u +%FT%TZ)" >> "$EV/meta.txt"
echo GATE-DONE >> "$EV/steps.txt"
