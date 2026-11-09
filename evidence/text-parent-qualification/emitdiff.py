#!/usr/bin/env python3
"""L555 delta check: compare two converter binaries over every committed .om file and every mode.

Usage: emitdiff.py OLD_BRIDGE NEW_BRIDGE OUT.json
Every source in the repository (tests/, evidence/, examples/, src/ excluded) is fed with each mode
byte the converter recognises. Output bytes and exit status must be identical, except (a) where the
new converter refuses a unit the old one accepted and the pinned seed also refuses it, or (b) where
both refuse with different codes (seeded-mode text: 24 now, before tokenizing). Each changed row is
listed with both statuses and the seed's status for the same unit.
"""
import hashlib, json, pathlib, subprocess, sys

old, new, out = sys.argv[1:4]
root = pathlib.Path('.')
seed = 'build/bootstrap/omc'
srcs = sorted(p for p in root.rglob('*.om') if 'build' not in p.parts and p.parts[0] != 'src' and '.git' not in p.parts)
modes = b'CPDQHRSEJWYLMV'  # every mode byte main() in src/toc.om recognises
def run(exe, data):
    r = subprocess.run([exe], input=data, capture_output=True, timeout=120)
    return r.returncode, r.stdout
rows, same, changed = [], 0, []
for p in srcs:
    body = p.read_bytes()
    sr = subprocess.run([seed], input=body, capture_output=True, timeout=120).returncode
    for m in modes:
        data = bytes([m]) + body
        a, b = run(old, data), run(new, data)
        if a == b:
            same += 1
            continue
        changed.append(dict(file=str(p), mode=chr(m), seed=sr, old=a[0], new=b[0],
                            old_sha=hashlib.sha256(a[1]).hexdigest(), new_sha=hashlib.sha256(b[1]).hexdigest(),
                            new_is_refusal=b[0] != 0 and not b[1]))
for c in changed:
    c['kind'] = 'new-refusal' if c['old'] == 0 else 'refusal-code'
ok = all(c['new_is_refusal'] and (c['old'] != 0 or c['seed'] != 0) for c in changed)
res = dict(sources=len(srcs), runs=len(srcs) * len(modes), identical=same, changed=changed, ok=ok,
           old=hashlib.sha256(pathlib.Path(old).read_bytes()).hexdigest(),
           new=hashlib.sha256(pathlib.Path(new).read_bytes()).hexdigest())
pathlib.Path(out).write_text(json.dumps(res, indent=1) + '\n')
kinds = {k: sum(c['kind'] == k for c in changed) for k in ('new-refusal', 'refusal-code')}
print(f"L555 EMITDIFF sources={len(srcs)} runs={res['runs']} identical={same} changed={len(changed)} {kinds} ok={ok}")
sys.exit(0 if ok else 1)
