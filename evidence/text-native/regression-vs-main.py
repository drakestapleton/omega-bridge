"""Evidence probe (test infrastructure): compare the private emitter built from main's src/toc.om
with the current one over every committed source and every emitter mode. Prints each difference
class; the expected classes are listed in README.md next to this file."""
import hashlib, json, os, pathlib, subprocess, sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
OLD, NEW = pathlib.Path(sys.argv[1]), ROOT / 'build/bridge'   # argv[1]: emitter built from main's toc.om
OLD_TOC, NEW_TOC = pathlib.Path(sys.argv[2]), ROOT / 'src/toc.om'  # argv[2]: main's toc.om
srcs = {}
for pat in ('tests/fixtures/*.om', 'tests/freest-fixtures/*.om', 'tests/cabi/*.om', 'tests/unsupported/*.om', 'tests/native/*.om'):
    for f in sorted(ROOT.glob(pat)): srcs[str(f.relative_to(ROOT))] = f.read_bytes()
for r in json.loads((ROOT / 'tests/refusals.json').read_text()): srcs['refusals:' + r['name']] = r['source'].encode()
def emit(exe, toc, mode, src):
    """Run one private emitter with the wrapper's exact stdin framing; fd 3 carries toc.om for cabi."""
    digest = hashlib.sha256(toc.read_bytes()).hexdigest().encode()
    data = bytes([mode]) + src
    if mode in (76, 77, 86): data += b'\n%s %s\n' % (digest, hashlib.sha256(src).hexdigest().encode())
    with open(toc, 'rb') as fd3:
        r = subprocess.run([str(exe)], input=data, capture_output=True, timeout=60, close_fds=False,
                           preexec_fn=lambda: os.dup2(fd3.fileno(), 3))
    return r.returncode, r.stdout.replace(digest, b'<TOC>'), r.stderr
modes = [67, 80, 68, 81, 72, 76, 77, 86, 69, 74, 82, 83, 87, 89]
# The two intended non-text changes: readonly C views gain const; the Python o_buf prelude
# line accepts bytes for readonly uchar views. Anything else that differs is listed as unexplained.
EXPLAINED = [(b'const void *', b'void *'),
             (b'return (type(p) is bytearray or (edit==2 and type(p) is bytes)) and len(p)==n', b'return type(p) is bytearray and len(p)==n')]
def normal(out):
    for new, old in EXPLAINED: out = out.replace(new, old)
    return out
same = 0; diffs = []
for name, src in srcs.items():
    for m in modes:
        a, b = emit(OLD, OLD_TOC, m, src), emit(NEW, NEW_TOC, m, src)
        if a == b: same += 1; continue
        kind = 'explained' if a[0] == b[0] and normal(a[1]) == normal(b[1]) and a[2] == b[2] else 'status-or-bytes'
        diffs.append(dict(source=name, mode=chr(m), kind=kind, old_status=a[0], new_status=b[0],
                          old_sha=hashlib.sha256(a[1]).hexdigest()[:16], new_sha=hashlib.sha256(b[1]).hexdigest()[:16]))
other = [d for d in diffs if d['kind'] != 'explained']
report = dict(sources=len(srcs), modes=len(modes), comparisons=len(srcs) * len(modes), identical=same,
              explained=len(diffs) - len(other), other=len(other), diffs=diffs)
(ROOT / 'evidence/text-native/regression-vs-main.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps({k: v for k, v in report.items() if k != 'diffs'}))
for d in other: print(d['source'], d['mode'], d['old_status'], '->', d['new_status'])
