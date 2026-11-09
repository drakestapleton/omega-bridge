"""L555 parent qualification probe (test instrument only; conversion lives in src/toc.om).

Independent of tests/text.py: its own sources, expectations, fuzzing and emitter mutants.
Usage: python3 evidence/text-parent-qualification/probe.py OUTDIR
Env: OMEGA_SEED (default build/bootstrap/omc), PROBE_JOBS (default 2).
"""
import concurrent.futures, errno, hashlib, json, os, pathlib, random, subprocess, sys, time

ROOT = pathlib.Path(__file__).resolve().parents[2]
os.chdir(ROOT)
OUT = pathlib.Path(sys.argv[1]).resolve()
OUT.mkdir(parents=True, exist_ok=True)
SEED = pathlib.Path(os.environ.get('OMEGA_SEED', 'build/bootstrap/omc')).resolve()
SEED_SHA = '191b776ef98821597c3e30655da6d680a9b66edbc9ceaca3c39c61ea6df098e9'
JOBS = int(os.environ.get('PROBE_JOBS', '2'))
CFLAGS = {'san': ['-std=gnu11', '-O1', '-Werror=discarded-qualifiers', '-fsanitize=address,undefined', '-fno-sanitize-recover=all'],
          'o2': ['-std=gnu11', '-O2', '-Werror=discarded-qualifiers']}
ORACLE_DIR = pathlib.Path.home() / 'handoffs/bridge-text-baseline'
ORACLE_SHA = {'baseline.json': '7a1520980e09f81c0793d59a0f435af7143501b0889d469efd3353c10297142d',
              'extended-native-oracle.json': '38221557cb0c1b818335113648ae4bde909273488596cadc1c6d1c1eb933c420'}


def sha(b): return hashlib.sha256(b).hexdigest()


def run(cmd, data=b'', cwd=None, timeout=120):
    # A freshly written executable can be briefly busy (ETXTBSY) while another probe thread's
    # fork still holds its write descriptor; that child execs within milliseconds, so retry.
    for attempt in range(50):
        try:
            r = subprocess.run([str(c) for c in cmd], input=data, capture_output=True, timeout=timeout, cwd=cwd)
            break
        except OSError as e:
            if e.errno != errno.ETXTBSY or attempt == 49: raise
            time.sleep(0.02)
    if r.returncode < 0: raise RuntimeError(('signal', [str(c) for c in cmd][:2], r.returncode))
    return r


def obs(r): return (r.returncode, r.stdout.hex(), r.stderr.hex())


assert sha(SEED.read_bytes()) == SEED_SHA, 'seed fingerprint'
ESC = {10: b'\\n', 9: b'\\t', 34: b'\\"', 92: b'\\\\'}
def lit(data, raw_tab=False):
    return b'"' + b''.join(bytes([v]) if (raw_tab and v == 9) else ESC.get(v, bytes([v])) for v in data) + b'"'


class Conv:
    """Converter under test: the pinned seed checks the unit, then EMITTER converts (tools/bridge semantics)."""
    def __init__(self, emitter, public):
        self.emitter, self.public = pathlib.Path(emitter).resolve(), public

    def convert(self, target, src, d):
        if self.public:
            (d / 'in.om').write_bytes(src)
            return run(['tools/bridge', {'C': 'c', 'P': 'python'}[target], d / 'in.om'])
        native = run([SEED], src)
        if native.returncode != 0: return subprocess.CompletedProcess(native.args, native.returncode, b'', native.stderr)
        return run([self.emitter], target.encode() + src)

    def direct(self, target, src):
        return run([self.emitter], target.encode() + src)


def native_of(src, d):
    n = run([SEED], src)
    if n.returncode != 0: return n.returncode, None
    assert len(n.stdout) > 120 and n.stdout[:4] == b'\x7fELF', 'native not ELF'
    exe = d / 'native'; exe.write_bytes(n.stdout); exe.chmod(0o755)
    return 0, obs(run([exe]))


def execute(target, code, d, cflags='san'):
    if target == 'C':
        f = d / 'out.c'; f.write_bytes(code)
        b = run(['gcc', *CFLAGS[cflags], f, '-o', d / f'out-{cflags}'])
        if b.returncode != 0: return ('cc-fail', b.stderr[:200].decode(errors='replace'))
        return obs(run([d / f'out-{cflags}']))
    f = d / 'out.py'; f.write_bytes(code)
    return obs(run([sys.executable, f]))


# ---------------------------------------------------------------- case generation
cases = []  # dict(name, src, expect=(status, stdout_bytes) or None, refuse=code or None, direct=code or None, cflags)
def case(name, src, expect=None, refuse=None, direct=None, both_cc=True):
    cases.append(dict(name=name, src=src, expect=expect, refuse=refuse, direct=direct, both_cc=both_cc))

frozen = []
for fn, want in ORACLE_SHA.items():
    raw = (ORACLE_DIR / fn).read_bytes(); assert sha(raw) == want, ('oracle drift', fn)
    for r in json.loads(raw)['cases']:
        src = bytes.fromhex(r['source_hex']) if 'source_hex' in r else r['source'].encode()
        assert sha(src) == r['source_sha256']
        frozen.append(r)
        if r['native_compile_rc']:
            case('frozen-' + r['name'], src, refuse=r['native_compile_rc'])
        else:
            case('frozen-' + r['name'], src, expect=(r['native_rc'], bytes.fromhex(r['native_stdout_hex'])))
assert len(frozen) == 17 and len({r['source_sha256'] for r in frozen}) == 17

BODY = b'fn main to int\nw = write 1 t 0 len t\nret int get t 0\nend\n'
for b in range(256):
    if b not in (10, 34, 92):
        case(f'raw-byte-{b}', b'text t "' + bytes([b]) + b'"\n' + BODY, expect=(b, bytes([b])))
for b in (9, 10, 34, 92):
    case(f'esc-byte-{b}', b'text t ' + lit(bytes([b])) + b'\n' + BODY, expect=(b, bytes([b])))

rng = random.Random(555)
NAMES = [b'xa', b'xb', b'xc', b'xd', b'xe', b'xf', b'xg', b'xh']
for k in range(60):
    nt = rng.randint(1, 8); ng = rng.randint(0, 8 - nt)
    texts = [bytes(rng.randrange(256) for _ in range(rng.choice([0, 1, 2, rng.randint(0, 300)]))) for _ in range(nt)]
    decl = []
    for i, t in enumerate(texts): decl.append(b'text ' + NAMES[i] + b' ' + lit(t, raw_tab=rng.random() < .5) + b'\n')
    for i in range(ng): decl.append(b'global mem' + bytes([97 + i]) + b' uchar 4\n')
    if rng.random() < .5:
        decl.insert(rng.randrange(len(decl) + 1), b'note ' + bytes(rng.choice([x for x in range(256) if x != 10]) for _ in range(rng.randint(0, 40))) + b'\n')
    rng.shuffle(decl)
    body, out = [], b''
    for _ in range(rng.randint(1, 6)):
        j = rng.randrange(nt); t = texts[j]
        off = rng.randint(0, len(t)); n = rng.randint(0, len(t) - off)
        body.append(b'w = write 1 %s %d %d' % (NAMES[j], off, n)); out += t[off:off + n]
    j = rng.randrange(nt)
    if texts[j]:
        idx = rng.randrange(len(texts[j])); body.append(b'i = ulong %d\nret int get %s i' % (idx, NAMES[j])); st = texts[j][idx]
    else:
        body.append(b'ret int len %s' % NAMES[j]); st = 0
    case(f'random-{k}', b''.join(decl) + b'fn main to int\n' + b'\n'.join(body) + b'\nend\n', expect=(st, out), both_cc=k < 10)

def eight(sizes, extra=b''):
    decl = b''.join(b'text ' + NAMES[i] + b' ' + lit(bytes([65 + i]) * s) + b'\n' for i, s in enumerate(sizes))
    body = b''.join(b'w = write 1 %s 0 len %s\n' % (NAMES[i], NAMES[i]) for i in range(len(sizes)))
    return extra + decl + b'fn main to int\n' + body + b'ret 0\nend\n', b''.join(bytes([65 + i]) * s for i, s in enumerate(sizes))
src, out = eight([4096] * 8); case('pool-exact-32768-over-8', src, expect=(0, out))
src, _ = eight([4096] * 7 + [4097]); case('pool-32769-over-8', src, refuse=14)
src, _ = eight([32768, 0]); case('pool-one-text-32768-then-empty', src, expect=(0, b'A' * 32768))
src, _ = eight([32768, 1]); case('pool-32768-then-one', src, refuse=14)
src, out = eight([1] * 8); case('table-8-texts', src, expect=(0, out))
src, _ = eight([1] * 8, b'global gz uchar 1\n'); case('table-8-texts-plus-global', src, refuse=14)
src, out = eight([1] * 7, b'global gz uchar 1\n'); case('table-7-texts-plus-global', src, expect=(0, out))
case('nine-texts', b''.join(b'text y%d "%d"\n' % (i, i) for i in range(9)) + b'fn main to int\nret 0\nend\n', refuse=14)
T2 = b'text t "AB"\nfn main to int\n'
case('get-at-len', T2 + b'i = ulong 2\nret int get t i\nend\n', expect=(103, b''))
case('get-huge', T2 + b'i = ulong 18446744073709551615\nret int get t i\nend\n', expect=(103, b''))
case('write-past-end', T2 + b'w = write 1 t 1 2\nret 0\nend\n', expect=(103, b''))
case('write-empty-at-end', T2 + b'w = write 1 t 2 0\nret int w\nend\n', expect=(0, b''))
case('empty-len', b'text t ""\nfn main to int\nret int len t\nend\n', expect=(0, b''))
case('empty-write', b'text t ""\nfn main to int\nw = write 1 t 0 0\nret int add w 5\nend\n', expect=(5, b''))
case('view-call-ok', b'text t "\x01\x02\xff"\nfn s a view uchar 3 to uchar\nret xor get a 0 get a 2\nend\nfn main to int\nret int s t\nend\n', expect=(254, b''))

REF = [  # (name, source, seed/wrapper code, direct converter code)
    ('esc-a', b'text t "\\a"\n', 22, 22), ('esc-squote', b"text t \"\\'\"\n", 22, 22), ('esc-r', b'text t "\\r"\n', 22, 22),
    ('esc-backslash-lf', b'text t "ab\\\n"\n', 22, 22), ('raw-lf', b'text t "a\nb"\n', 22, 22), ('eof-open', b'text t "abc', 22, 22),
    ('eof-backslash', b'text t "abc\\', 22, 22), ('junk-after', b'text t "ab"z\n', 22, 22), ('high-after', b'text t "ab"\xff\n', 22, 22),
    ('space-junk', b'text t "ab" z\n', None, 16), ('no-name', b'text "ab"\n', None, None), ('two-literals', b'text t "a" "b"\n', None, 16),
    ('put-text', b'text t "ab"\nfn main to int\nput t 1 0\nret 0\nend\n', 20, 20),
    ('read-text', b'text t "ab"\nfn main to int\nn = read 0 t 0 2\nret 0\nend\n', 20, 20),
    ('edit-call', b'text t "ab"\nfn e a edit uchar 2 to void\nend\nfn main to int\ne t\nret 0\nend\n', 20, 20),
    ('const-oob', b'text t "ab"\nfn main to int\nx = get t 9\nret 0\nend\n', 21, None),
    ('inline-literal', b'text t "ab"\nfn main to int\nw = write 1 "ab" 0 2\nret 0\nend\n', 16, None),
    # Whole-core review findings F1-F4 (seed refusals the converter must also make on its own).
    ('dup-global-text', b'global a uchar 4\ntext a "x"\n', 10, 10), ('dup-text-global', b'text a "x"\nglobal a uchar 4\n', 10, 10),
    ('dup-text-fn', b'text f "x"\nfn f to int\nret 0\nend\n', 10, 10), ('dup-fn-text', b'fn f to int\nret 0\nend\ntext f "x"\n', 10, 10),
    ('dup-global-global', b'global a uchar 4\nglobal a uchar 4\n', 10, 10), ('dup-text-text', b'text a "x"\ntext a "x"\n', 10, 10),
    ('long-text-name', b'text abcdefghi "x"\n', 13, 13), ('long-global-name', b'global abcdefghi uchar 1\n', 13, 13),
    ('global-junk', b'global g uchar 4 junk\n', 5, 16),
    ('empty-literal-index', b'text e ""\nfn main to int\nret int get e 0\nend\n', 21, 21),
    ('global-literal-put', b'global g uchar 4\nfn main to int\nput g 4 1\nret 0\nend\n', 21, 21),
    ('dup-global-fn', b'global f uchar 4\nfn f to int\nret 0\nend\n', 10, 10),
    ('local-literal-put', b'fn main to int\na = new uchar 4 0\nput a 4 1\nret 0\nend\n', 21, 21),
    # Seed keyword table and parameter-name rules (found while closing F1-F4).
    ('kw-global', b'global if uchar 4\n', 16, 16), ('kw-text', b'text ret "a"\n', 16, 16),
    ('kw-fn', b'fn while to int\nret 0\nend\n', 16, 16), ('kw-param', b'fn f own ulong to ulong\nret own\nend\n', 16, 16),
    ('param-long', b'fn f abcdefghi ulong to ulong\nret abcdefghi\nend\n', 13, 13),
    ('param-dup', b'fn f a ulong a ulong to ulong\nret a\nend\n', 10, 10),
    ('param-global', b'global g uchar 4\nfn f g ulong to ulong\nret g\nend\n', 10, 10),
    ('param-self', b'fn f f ulong to ulong\nret f\nend\n', 10, 10),
    ('param-later-fn', b'fn f h ulong to ulong\nret h\nend\nfn h to int\nret 0\nend\n', 10, 10),
    ('kw-local', b'fn main to int\nown = ulong 1\nret 0\nend\n', 9, 16),
]
for name, body, code, dcode in REF:
    src = body if b'fn main' in body or name.startswith('eof') else body + b'fn main to int\nret 0\nend\n'
    case('refuse-' + name, src, refuse=code if code else 'seed', direct=dcode if dcode else 'nonzero')
# Near misses the seed accepts: keyword prefixes/suffixes, a parameter named like a global declared below.
case('accept-near-keyword', b'global ifx uchar 4\ntext owns "b"\nfn gets a ulong to ulong\nret add a ulong len owns\nend\nfn main to int\nput ifx 0 2\nret int gets ulong get ifx 0\nend\n')
case('accept-param-later-global', b'fn f g ulong to ulong\nret g\nend\nglobal g uchar 4\nfn main to int\nput g 0 1\nret int f 7\nend\n')

FZ = b'text xa "A\\t\\"\\\\\x00\xff"\ntext xb ""\nnote x"\nfn main to int\nw = write 1 xa 1 4\nret int len xa\nend\n'
for i in range(len(FZ)):
    for r in (0x00, 0x09, 0x0a, 0x20, 0x22, 0x5c, 0xff, 0x78):
        if FZ[i] != r: case(f'fuzz-{i}-{r:02x}', FZ[:i] + bytes([r]) + FZ[i + 1:], both_cc=False)
for i in range(len(FZ) + 1): case(f'prefix-{i}', FZ[:i], both_cc=False)


# ---------------------------------------------------------------- checking
def check(conv, c, scratch):
    d = scratch / c['name']; d.mkdir(parents=True, exist_ok=True)
    row = dict(name=c['name'], source_sha256=sha(c['src']), fails=[])
    nrc, nobs = native_of(c['src'], d)
    row['native_compile'] = nrc; row['native'] = nobs
    def fail(msg): row['fails'].append(msg)
    if c['expect'] is not None:
        if nrc != 0: fail(f'native refused {nrc}')
        elif (nobs[0], nobs[1]) != (c['expect'][0], c['expect'][1].hex()) or nobs[2]: fail('native differs from independent expectation')
    if isinstance(c['refuse'], int) and nrc != c['refuse'] and c['refuse'] != 14: fail(f'native code {nrc} != {c["refuse"]}')
    for target in ('C', 'P'):
        p = conv.convert(target, c['src'], d)
        row[f'{target}_convert'] = p.returncode
        want_refuse = nrc if nrc else (c['refuse'] if isinstance(c['refuse'], int) else None)
        if want_refuse:
            if p.returncode != want_refuse or p.stdout: fail(f'{target} refusal {p.returncode} stdout={len(p.stdout)} want {want_refuse}')
            continue
        if p.returncode != 0 or not p.stdout: fail(f'{target} convert rc {p.returncode}'); continue
        row[f'{target}_sha256'] = sha(p.stdout)
        flavours = ['san', 'o2'] if (target == 'C' and c['both_cc']) else ['san']
        for fl in flavours:
            got = execute(target, p.stdout, d, fl)
            row[f'{target}_{fl}'] = got
            if got != nobs: fail(f'{target}/{fl} {got[:2] if got[0] != "cc-fail" else got} != native {nobs[:2]}')
    if c['direct'] is not None:
        for target in ('C', 'P'):
            r = conv.direct(target, c['src'])
            row[f'direct_{target}'] = r.returncode
            ok = (r.returncode != 0 if c['direct'] == 'nonzero' else r.returncode == c['direct']) and not r.stdout
            if not ok: fail(f'direct {target} rc {r.returncode} stdout={len(r.stdout)} want {c["direct"]}')
    row['ok'] = not row['fails']
    return row


LIBSRC = b'fn pick a view uchar 3 to uchar\nret get a 2\nend\nfn poke a edit uchar 3 to uchar\nput a 0 120\nret get a 1\nend\n'
PYCALLER = r'''
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location('lib', sys.argv[1]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
def t(f, *a):
    try: return list(f(*a))
    except Exception as e: return ['raised', type(e).__name__]
ro = b'abc'; mu = bytearray(b'abc'); fz = b'xyz'
res = dict(view_bytes=t(m.omega_pick, ro, 3), view_bytearray=t(m.omega_pick, bytearray(b'abc'), 3),
           view_short=t(m.omega_pick, b'ab', 3), view_long=t(m.omega_pick, b'abcd', 3), view_n_mismatch=t(m.omega_pick, ro, 4),
           view_memoryview=t(m.omega_pick, memoryview(ro), 3), view_str=t(m.omega_pick, 'abc', 3), view_list=t(m.omega_pick, [97, 98, 99], 3),
           edit_bytes=t(m.omega_poke, fz, 3), edit_bytes_unchanged=fz == b'xyz',
           edit_bytearray=t(m.omega_poke, mu, 3), edit_bytearray_after=mu.hex(), view_after_ok=t(m.omega_pick, ro, 3), ro_unchanged=ro == b'abc')
print(json.dumps(res))
'''
PY_WANT = dict(view_bytes=[0, 99], view_bytearray=[0, 99], view_short=[8, None], view_long=[8, None], view_n_mismatch=[8, None],
               view_memoryview=[8, None], view_str=[8, None], view_list=[8, None], edit_bytes=[8, None], edit_bytes_unchanged=True,
               edit_bytearray=[0, 98], edit_bytearray_after='786263', view_after_ok=[0, 99], ro_unchanged=True)
C_OK = b'#include "lib.c"\nint main(void){static const uint8_t ro[3]={97,98,99};uint8_t mu[3]={97,98,99};uint64_t o=0;\nif(omega_pick(&o,ro,3)||o!=99)return 1;if(omega_pick(&o,ro,2)!=8)return 2;\nif(omega_poke(&o,mu,3)||o!=98||mu[0]!=120)return 3;return 0;}\n'
C_BAD = b'#include "lib.c"\nint main(void){static const uint8_t ro[3]={97,98,99};uint64_t o=0;return omega_poke(&o,ro,3);}\n'


def library(conv, scratch):
    d = scratch / 'library'; d.mkdir(parents=True, exist_ok=True)
    res = dict(fails=[])
    py = conv.convert('P', LIBSRC, d)
    if py.returncode: res['fails'].append(f'P convert {py.returncode}')
    else:
        (d / 'lib.py').write_bytes(py.stdout); (d / 'caller.py').write_text(PYCALLER)
        r = run([sys.executable, d / 'caller.py', d / 'lib.py'])
        got = json.loads(r.stdout) if r.returncode == 0 else {'rc': r.returncode, 'err': r.stderr[-300:].decode(errors='replace')}
        res['python'] = got
        if got != PY_WANT: res['fails'].append('python library calls differ')
    c = conv.convert('C', LIBSRC, d)
    if c.returncode: res['fails'].append(f'C convert {c.returncode}')
    else:
        (d / 'lib.c').write_bytes(c.stdout)
        for nm, body, want_build in (('ok', C_OK, True), ('bad', C_BAD, False)):
            (d / f'{nm}.c').write_bytes(body)
            b = run(['gcc', *CFLAGS['san'], d / f'{nm}.c', '-o', d / nm], cwd=d)
            res[f'c_{nm}_build'] = b.returncode
            if (b.returncode == 0) != want_build: res['fails'].append(f'C {nm} build rc {b.returncode}')
            elif want_build:
                r = run([d / nm]); res['c_ok_run'] = r.returncode
                if r.returncode: res['fails'].append(f'C ok caller rc {r.returncode}')
    # Emitted text storage sits in a read-only section (C) and is immutable bytes (Python).
    src = b'text t "AB"\nfn main to int\nw = write 1 t 0 len t\nret 0\nend\n'
    c = conv.convert('C', src, d)
    if c.returncode == 0:
        (d / 'ro.c').write_bytes(c.stdout)
        b = run(['gcc', '-std=gnu11', '-O0', '-c', d / 'ro.c', '-o', d / 'ro.o'])
        syms = run(['nm', d / 'ro.o']).stdout.decode()
        kinds = {l.split()[-1]: l.split()[-2] for l in syms.splitlines() if l.split() and l.split()[-1] in ('g0', 'g0_n')}
        res['c_symbol_kinds'] = kinds
        if b.returncode or kinds != {'g0': 'r', 'g0_n': 'r'}: res['fails'].append(f'C text symbols not local read-only: {kinds}')
    p = conv.convert('P', src, d)
    if p.returncode == 0:
        (d / 'ro.py').write_bytes(p.stdout)
        r = run([sys.executable, '-c', "import runpy,sys;g=runpy.run_path(sys.argv[1])['g0'];print(type(g).__name__)", d / 'ro.py'])
        res['python_storage_type'] = r.stdout.decode().strip()
        if res['python_storage_type'] != 'bytes': res['fails'].append('python text storage not bytes')
    res['ok'] = not res['fails']
    return res


def run_all(conv, label, subset=None):
    scratch = OUT / 'scratch' / label
    sel = [c for c in cases if subset is None or subset(c['name'])]
    with concurrent.futures.ThreadPoolExecutor(max_workers=JOBS) as pool:
        rows = list(pool.map(lambda c: check(conv, c, scratch), sel))
    lib = library(conv, scratch)
    return rows, lib


if __name__ == '__main__':
    mode = os.environ.get('PROBE_MODE', 'head')
    if mode == 'head':
        conv = Conv('build/bridge', public=True)
        only = os.environ.get('PROBE_ONLY')
        if only: cases[:] = [c for c in cases if c['name'].startswith(tuple(only.split(',')))]
        rows, lib = run_all(conv, 'head')
        failed = [r for r in rows if not r['ok']]
        report = dict(head=run(['git', 'rev-parse', 'HEAD']).stdout.decode().strip(), toc_sha256=sha(pathlib.Path('src/toc.om').read_bytes()),
                      bridge_sha256=sha(pathlib.Path('build/bridge').read_bytes()), seed_sha256=SEED_SHA, oracle_sha256=ORACLE_SHA,
                      cases=len(rows), passed=len(rows) - len(failed), library=lib,
                      kinds={k: sum(r['name'].startswith(k) for r in rows) for k in ('frozen', 'raw-byte', 'esc-byte', 'random', 'pool', 'table', 'refuse', 'fuzz', 'prefix')},
                      fuzz_seed_accepted=sum(1 for r in rows if r['name'].startswith(('fuzz', 'prefix')) and r['native_compile'] == 0),
                      rows=rows)
        (OUT / 'head-results.json').write_text(json.dumps(report, indent=1) + '\n')
        for r in failed: print('FAIL', r['name'], r['fails'][:3])
        if not lib['ok']: print('FAIL library', lib['fails'])
        print(f"L555 HEAD cases={len(rows)} passed={report['passed']} library={'PASS' if lib['ok'] else 'FAIL'} fuzz_seed_accepted={report['fuzz_seed_accepted']} RC={int(bool(failed) or not lib['ok'])}")
        sys.exit(bool(failed) or not lib['ok'])
    # Mutant mode: emitter compiled from a mutated src/toc.om; the probe must fail.
    emitter = pathlib.Path(os.environ['PROBE_EMITTER'])
    conv = Conv(emitter, public=False)
    for c in cases: c['both_cc'] = False
    rows, lib = run_all(conv, 'mutant-' + mode, lambda n: not n.startswith(('fuzz', 'prefix')))
    failed = [r for r in rows if not r['ok']]
    report = dict(mutant=mode, emitter_sha256=sha(emitter.read_bytes()), cases=len(rows), failed=len(failed),
                  first_failures=[(r['name'], r['fails'][:2]) for r in failed[:8]], library_fails=lib['fails'])
    (OUT / f'mutant-{mode}.json').write_text(json.dumps(report, indent=1) + '\n')
    caught = bool(failed) or not lib['ok']
    print(f"L555 MUTANT {mode} failed_cases={len(failed)} library_fails={len(lib['fails'])} CAUGHT={int(caught)}")
    sys.exit(0 if caught else 1)
