"""Test infrastructure only: text fixtures, native/C/Python oracles, library callers and
valid compiled mutants. Text conversion itself lives in src/toc.om."""
import concurrent.futures, errno, hashlib, json, os, pathlib, subprocess, sys, time
ROOT = pathlib.Path(__file__).resolve().parents[1]
os.chdir(ROOT)
SEED = os.environ.get('OMEGA_SEED', 'build/bootstrap/omc')
B = ROOT / 'build/text'
B.mkdir(parents=True, exist_ok=True)
CFLAGS = ['-std=gnu11', '-O1', '-Werror=discarded-qualifiers', '-fsanitize=undefined', '-fno-sanitize-recover=all']
def sha(b): return hashlib.sha256(b).hexdigest()
def run(cmd, data=b''):
    # A freshly written executable can be briefly busy (ETXTBSY) while another worker thread's
    # fork still holds its write descriptor until that child execs; retry for up to one second.
    for attempt in range(50):
        try:
            r = subprocess.run([str(c) for c in cmd], input=data, capture_output=True, timeout=60)
            break
        except OSError as e:
            if e.errno != errno.ETXTBSY or attempt == 49: raise
            time.sleep(0.02)
    assert r.returncode >= 0, ('signal', cmd, r.returncode)
    return r
def obs(r): return dict(status=r.returncode, stdout_hex=r.stdout.hex(), stderr_hex=r.stderr.hex())
def ok(r):
    assert r.returncode == 0, r.stderr[:300]
    return r
def elf(path, data):
    assert len(data) >= 120 and data[:5] == b'\x7fELF\x02' and data[18:20] == b'\xb7\x00', 'not an AArch64 ELF'
    path.write_bytes(data); path.chmod(0o755)
def execute(target, text, d, probe=None):
    """Compile/run one emitted C or Python file; probe replaces the program's own main."""
    f = d / ('out.c' if target == 'c' else 'out.py')
    f.write_bytes(text)
    if target == 'c':
        ok(run(['gcc', *CFLAGS, f, '-o', d / 'out']))
        return run([d / 'out'])
    ok(run([sys.executable, '-m', 'py_compile', f]))
    return run([sys.executable, '-c', probe, f]) if probe else run([sys.executable, f])

ESC = {10: b'\\n', 9: b'\\t', 34: b'\\"', 92: b'\\\\'}
def lit(data): return b'"' + b''.join(ESC.get(v, bytes([v])) for v in data) + b'"'
def prog(data, body=b'w = write 1 t 0 len t\nret 0', prefix=b''):
    return prefix + b'text t ' + lit(data) + b'\nfn main to int\n' + body + b'\nend\n'

cases = []
def positive(name, src, out=b'', status=0, error=None, native_error=None, errout=b''):
    cases.append(dict(name=name, src=src if isinstance(src, bytes) else src.encode(), out=out if isinstance(out, bytes) else out.encode(),
                      status=status, error=error, native_error=native_error, errout=errout))
base = json.loads(pathlib.Path('evidence/text-parent-baseline/baseline.json').read_text())
assert sha(pathlib.Path(SEED).read_bytes()) == base['seed_sha256']
for r in base['cases']:
    cases.append(dict(name='parent-' + r['name'], src=r['source'].encode(), out=bytes.fromhex(r.get('expected_stdout_hex', '')), status=0,
                      error=r['native_compile_rc'] or None, native_error=r['native_compile_rc'], errout=b'', parent=True))
positive('all-256-bytes', prog(bytes(range(256))), bytes(range(256)))
for i in range(256): positive(f'byte-{i}', prog(bytes([i])), bytes([i]))
positive('raw-cr-tab', b'text t "A\r\tZ"\nfn main to int\nw = write 1 t 0 len t\nret int len t\nend\n', b'A\r\tZ', 4)
inject = b'"; _os._exit(99) # \\xFA0123\n*/ int main(){return 99;}'
positive('target-injection', prog(inject), inject)
positive('read-only-view', 'text t "A\\nB"\nfn pass a view uchar 3 to long\nret write 1 a 0 len a\nend\nfn main to int\nn = pass t\nret int n\nend\n', 'A\nB', 3)
positive('view-forward', 'text t "A\\tB"\nfn pass a view uchar 3 to uchar\nret get a 1\nend\nfn more a view uchar 3 to uchar\nret pass a\nend\nfn main to int\nret int more t\nend\n', '', 9)
positive('empty-view', 'text t ""\nfn size a view uchar 0 to ulong\nret len a\nend\nfn main to int\nret int size t\nend\n', error=8, native_error=8)
positive('view-length-mismatch', 'text t "AB"\nfn pass a view uchar 3 to uchar\nret get a 0\nend\nfn main to int\nret int pass t\nend\n', error=7, native_error=7)
positive('prefix-names', 'text abc "A"\ntext abcdefgh "B"\ntext ab "C"\nfn main to int\nw = write 1 abc 0 len abc\nw = write 1 abcdefgh 0 len abcdefgh\nw = write 1 ab 0 len ab\nret 0\nend\n', 'ABC')
positive('texts-after-function', 'text t "A"\nfn main to int\nw = write 1 t 0 len t\nret 0\nend\ntext last "B"\n', 'A')
positive('texts-and-globals', 'text t "A"\nglobal g uchar 1\ntext u "B"\nfn main to int\nput g 0 get u 0\nw = write 1 t 0 1\nw = write 1 g 0 1\nret 0\nend\n', 'AB')
for n in (8, 9):
    positive(f'combined-table-{n}', ''.join(f'global g{i} uchar 1\n' if i % 2 else f'text t{i} "{i}"\n' for i in range(n)) + 'fn main to int\nret 0\nend\n', error=14 if n == 9 else None)
for n in (32768, 32769): positive(f'pool-{n}', prog(b'A' * n, b'ret int len t'), status=n % 256, error=14 if n == 32769 else None)
positive('shared-pool-limit', b'text a ' + lit(b'A' * 16384) + b'\ntext t ' + lit(b'B' * 16385) + b'\nfn main to int\nret 0\nend\n', error=14)
positive('dynamic-last', prog(bytes([0, 255]), b'i = ulong 1\nret int get t i'), status=255)
positive('dynamic-bounds', prog(b'AB', b'i = ulong 2\nret int get t i'), status=103)
positive('empty-bounds', prog(b'', b'i = ulong 0\nret int get t i'), status=103)
positive('write-slice', prog(bytes([1, 0, 255, 2]), b'w = write 1 t 1 2\nret int w'), bytes([0, 255]), 2)
positive('empty-write-at-end', prog(b'ABC', b'w = write 1 t len t 0\nret int w'))
positive('write-bounds', prog(b'AB', b'w = write 1 t 1 2\nret 0'), status=103)
positive('write-overflow', prog(b'AB', b'w = write 1 t ulong 18446744073709551615 2\nret 0'), status=103)
positive('stderr-bytes', prog(b'ABC', b'w = write 2 t 0 len t\nret 0'), errout=b'ABC')
positive('bad-fd', prog(b'ABC', b'w = write int -1 t 0 len t\nret int neg w'), status=9)
positive('text_target', 'text t "abc"\nfn main to int\nret 0\nend\n')
positive('NATIVE-developer-fixture', 'text msg "NATIVE\\n"\nfn main to int\nw = write 1 msg 0 len msg\nret 23\nend\n', 'NATIVE\n', 23)
positive('note-quote', prog(b'A', prefix=b'note unmatched " and \\q\n'), 'A')
positive('note-raw-zero', prog(b'A', b'ret 0', bytes([110, 111, 116, 101, 32, 0, 255, 10])))
for name, prefix, code in [
        ('escape-zero', b'text t "\\0"\n', 22), ('escape-hex', b'text t "\\x41"\n', 22), ('escape-cr', b'text t "\\r"\n', 22),
        ('quote-adjacent', b'text t "ab"x\n', 22), ('quote-backslash-eof', b'text t "ab\\', 22), ('quote-eof', b'text t "ab', 22),
        ('duplicate', b'text t "a"\ntext t "b"\n', 10), ('global-collision', b'global t uchar 1\ntext t "b"\n', 10),
        ('long-name', b'text abcdefghi "a"\n', 13), ('missing-literal', b'text t abc\n', 16), ('raw-lf', b'text t "a\nb"\n', 22),
        ('outside-zero', b'\0', 16), ('outside-control', b'\1', 16), ('after-quote-control', b'text t "a"\1\n', 16)]:
    positive(name, prefix + b'fn main to int\nret 0\nend\n', error=code, native_error=code)
for name, body, code in [('readonly-put', 'put t 0 1', 20), ('readonly-read', 'n = read 0 t 0 1', 20), ('readonly-edit', 'touch t', 20),
                         ('constant-bounds', 'x = get t 2', 21), ('inline-get', 'x = get "ab" 0', 16), ('inline-write', 'x = write 1 "ab" 0 2', 16)]:
    positive(name, 'text t "ab"\nfn touch a edit uchar 2 to void\nend\nfn main to int\n' + body + '\nret 0\nend\n', error=code, native_error=code)
trunc = prog(bytes([65, 0, 34, 92, 10, 255]))
for i in range(len(trunc) + 1): cases.append(dict(name=f'prefix-{i}', src=trunc[:i], probe=True))

def check(c):
    d = B / c['name']; d.mkdir(exist_ok=True)
    native = run([SEED], c['src'])
    if c.get('native_error') is not None: assert native.returncode == c['native_error'], ('native refusal code', native.returncode)
    elif not c.get('probe'): assert native.returncode == 0, native.stderr
    expected = None
    if native.returncode == 0:
        elf(d / 'native', native.stdout); expected = obs(run([d / 'native']))
    (d / 'input.om').write_bytes(c['src'])
    rows = []
    for target in ('c', 'python'):
        row = dict(case=c['name'], target=target, source_sha256=sha(c['src']), native_compile=native.returncode)
        try:
            p = run(['tools/bridge', target, d / 'input.om'])
            refusal = native.returncode or c.get('error')
            row['convert_status'] = p.returncode
            if refusal:
                assert p.returncode == refusal and not p.stdout and f'error {refusal}'.encode() in p.stderr, (refusal, p.returncode, p.stderr[:200])
            else:
                assert p.returncode == 0 and p.stdout, p.stderr[:300]
                row['output_sha256'] = sha(p.stdout)
                got = obs(execute(target, p.stdout, d))
                row['native'], row['actual'] = expected, got
                assert got == expected, ('target differs from native', got['status'], expected['status'])
                if not c.get('probe'):
                    assert (expected['status'], expected['stdout_hex'], expected['stderr_hex']) == (c['status'], c['out'].hex(), c['errout'].hex()), ('native differs from independent expectation', expected)
            row['ok'] = True
        except Exception as e:
            row['ok'] = False; row['error'] = repr(e)[:300]
            print('FAIL', c['name'], target, row['error'])
        rows.append(row)
    return rows

with concurrent.futures.ThreadPoolExecutor(max_workers=int(os.environ.get('TEXT_JOBS', '2'))) as pool:
    rows = [r for rs in pool.map(check, cases) for r in rs]

# Controls: valid compiled emitter mutants and real library callers.
controls = []
def control(name, target, caught, **kw):
    controls.append(dict(name=name, target=target, caught=bool(caught), **kw))
    if not caught: print('FAIL control', name, target, kw)
CTRL = B / 'controls'; CTRL.mkdir(exist_ok=True)
SRC = b'text t "A\\n\\"\\\\\\tB"\nfn main to int\nw = write 1 t 0 len t\nret int w\nend\n'
native = ok(run([SEED], SRC)); elf(CTRL / 'native', native.stdout)
EXPECT = obs(run([CTRL / 'native']))
assert EXPECT == dict(status=6, stdout_hex='410a225c0942', stderr_hex=''), EXPECT
ORIGINAL = pathlib.Path('src/toc.om').read_text()
def mutant_emitter(name, old, new):
    assert ORIGINAL.count(old) == 1, ('mutation anchor', name)
    src = ORIGINAL.replace(old, new)
    compiled = ok(run([SEED], src.encode()))
    e = CTRL / f'{name}.emitter'; elf(e, compiled.stdout)
    return e, sha(src.encode()), sha(compiled.stdout)
for name, old, new in [('decoded-byte', 'put textbuf u b', 'put textbuf u xor b uchar 1'),
                       ('decoded-length', 'put g_len i sub get textuse 0 get g_pos i', 'put g_len i sub sub get textuse 0 get g_pos i 1'),
                       ('escape-decoding', 'b = uchar 10', 'b = uchar 13')]:
    e, ssha, esha = mutant_emitter(name, old, new)
    for target in ('c', 'python'):
        d = CTRL / f'{name}-{target}'; d.mkdir(exist_ok=True)
        emitted = ok(run([e], (b'C' if target == 'c' else b'P') + SRC)).stdout
        got = obs(execute(target, emitted, d))
        control(name, target, got != EXPECT and got['stderr_hex'] == '', mutant_source_sha256=ssha, mutant_emitter_sha256=esha, actual=got, expected=EXPECT)

# Emitted storage is immutable: C const object, Python bytes; mutating the output is detected.
PYPROBE = "import runpy,sys\nm=runpy.run_path(sys.argv[1])\np=m['g0']\nif type(p) is not bytes: sys.exit(77)\ntry: p[0]=1\nexcept TypeError: sys.exit(0)\nsys.exit(78)\n"
# The C length is a const internal object too, so a linked caller cannot widen o_get's bound.
for target in ('c', 'python'):
    (CTRL / 'ro.om').write_bytes(SRC)
    text = ok(run(['tools/bridge', target, CTRL / 'ro.om'])).stdout
    if target == 'c':
        text = b'#define OMEGA_LIBRARY\n' + text + b'\nint main(void){return _Generic(&g0[0],const uint8_t*:0,default:77)+_Generic(&g0_n,const uint64_t*:0,default:1);}\n'
        mutants = [('immutable-storage-mutant', b'static const uint8_t g0', b'static uint8_t g0', 77),
                   ('immutable-length-mutant', b'static const uint64_t g0_n', b'uint64_t g0_n', 1)]
    else:
        mutants = [('immutable-storage-mutant', b'g0=bytes((', b'g0=bytearray((', 77)]
    variants = [('immutable-storage', text, 0)]
    for label, old, new, want in mutants:
        assert text.count(old) == 1, (label, target)
        variants.append((label, text.replace(old, new), want))
    for label, body, want in variants:
        d = CTRL / f'{label}-{target}'; d.mkdir(exist_ok=True)
        got = execute(target, body, d, PYPROBE if target == 'python' else None)
        control(label, target, got.returncode == want and not got.stderr, status=got.returncode)

# The converter's own refusals, without the seed in front (tools/bridge runs the seed first).
# Each source differs from the accepted 'clean' program only in the text line or the body.
MAIN = b'fn main to int\nret 0\nend\n'
direct = []
for name, src, want in [('clean', b'text t "ab"\n' + MAIN, 0), ('raw-lf', b'text t "a\nb"\n' + MAIN, 22),
                        ('unterminated', b'text t "ab', 22), ('unknown-escape', b'text t "a\\qb"\n' + MAIN, 22),
                        ('junk-after-quote', b'text t "ab"x\n' + MAIN, 22), ('trailing-token', b'text t "ab" junk\n' + MAIN, 16),
                        ('no-quote', b'text t ab\n' + MAIN, 16),
                        ('put-text', b'text t "ab"\nfn main to int\nput t 0 1\nret 0\nend\n', 20),
                        ('read-text', b'text t "ab"\nfn main to int\nn = read 0 t 0 1\nret 0\nend\n', 20),
                        ('edit-text', b'text t "ab"\nfn f a edit uchar 2 to void\nput a 0 1\nend\nfn main to int\nf t\nret 0\nend\n', 20),
                        # L555 whole-core review: names, trailing tokens and literal indices the seed refuses.
                        ('global-then-text', b'global a uchar 4\ntext a "x"\n' + MAIN, 10), ('text-then-global', b'text a "x"\nglobal a uchar 4\n' + MAIN, 10),
                        ('text-then-text', b'text a "x"\ntext a "y"\n' + MAIN, 10), ('global-then-global', b'global a uchar 4\nglobal a uchar 4\n' + MAIN, 10),
                        ('text-then-fn', b'text f "x"\nfn f to int\nret 0\nend\n' + MAIN, 10), ('fn-then-global', b'fn f to int\nret 0\nend\nglobal f uchar 4\n' + MAIN, 10),
                        ('long-text-name', b'text abcdefghi "x"\n' + MAIN, 13), ('long-global-name', b'global abcdefghi uchar 1\n' + MAIN, 13),
                        ('global-trailing-token', b'global g uchar 4 junk\n' + MAIN, 16),
                        ('empty-text-literal-index', b'text e ""\nfn main to int\nret int get e 0\nend\n', 21),
                        ('text-literal-index', b'text t "ab"\nfn main to int\nret int get t 2\nend\n', 21),
                        ('global-literal-put', b'global g uchar 4\nfn main to int\nput g 4 1\nret 0\nend\n', 21),
                        ('global-then-fn', b'global f uchar 4\nfn f to int\nret 0\nend\n' + MAIN, 10),
                        ('local-literal-put', b'fn main to int\na = new uchar 4 0\nput a 4 1\nret 0\nend\n', 21),
                        ('keyword-global', b'global own uchar 4\n' + MAIN, 16), ('keyword-text', b'text u8 "a"\n' + MAIN, 16),
                        ('keyword-fn', b'fn get to int\nret 0\nend\n' + MAIN, 16),
                        ('near-keyword-names', b'global ifx uchar 4\ntext owns "b"\nfn gets to int\nret 0\nend\n' + MAIN, 0),
                        ('keyword-param', b'fn f own ulong to ulong\nret own\nend\n' + MAIN, 16),
                        ('long-param', b'fn f abcdefghi ulong to ulong\nret abcdefghi\nend\n' + MAIN, 13),
                        ('param-then-param', b'fn f a ulong a ulong to ulong\nret a\nend\n' + MAIN, 10),
                        ('global-then-param', b'global g uchar 4\nfn f g ulong to ulong\nret g\nend\n' + MAIN, 10),
                        ('text-then-param', b'text t "a"\nfn f t ulong to ulong\nret t\nend\n' + MAIN, 10),
                        ('param-then-later-fn', b'fn f h ulong to ulong\nret h\nend\nfn h to int\nret 0\nend\n' + MAIN, 10),
                        ('param-then-later-global', b'fn f g ulong to ulong\nret g\nend\nglobal g uchar 4\n' + MAIN, 0),
                        ('keyword-local', b'fn main to int\nown = ulong 1\nret 0\nend\n', 16)]:
    for mode in (b'C', b'P'):
        r = run(['build/bridge'], mode + src)
        direct.append(dict(name=name, mode=mode.decode(), want=want, status=r.returncode, ok=r.returncode == want and bool(r.stdout) == (want == 0)))
        if not direct[-1]['ok']: print('FAIL direct', direct[-1])
# Seeded modes refuse a text line (24) before reading its bytes, raw NUL included.
for mode in (b'D', b'Q'):
    r = run(['build/bridge'], mode + b'text t "a\0b"\n' + MAIN)
    direct.append(dict(name='seeded-text-nul', mode=mode.decode(), want=24, status=r.returncode, ok=r.returncode == 24 and not r.stdout))
    if not direct[-1]['ok']: print('FAIL direct', direct[-1])
# Seeded modes also refuse the seeded frontend's further keywords (16); the baseline seed accepts them.
# The draft-1049 profile (E) adds its own words; the e5 profile (D) accepts those.
for name, src, mode, want in (('seeded-keyword-param', b'fn f const ulong to ulong\nret const\nend\n', b'C', 0),
                              ('seeded-keyword-param', b'fn f const ulong to ulong\nret const\nend\n', b'D', 16),
                              ('seeded-keyword-param', b'fn f const ulong to ulong\nret const\nend\n', b'Q', 16),
                              ('draft-keyword-param', b'fn f qty ulong to ulong\nret qty\nend\n', b'D', 0),
                              ('draft-keyword-param', b'fn f qty ulong to ulong\nret qty\nend\n', b'E', 16)):
    r = run(['build/bridge'], mode + src + MAIN)
    direct.append(dict(name=name, mode=mode.decode(), want=want, status=r.returncode, ok=r.returncode == want and bool(r.stdout) == (want == 0)))
    if not direct[-1]['ok']: print('FAIL direct', direct[-1])
# Cabi library modes (no body pass) still refuse a parameter named like a function declared below (10),
# reported at the parameter's function line as the seed does.
FIX = (ROOT / 'tests/cabi/fixture.om').read_bytes()
BADFIX = FIX.replace(b'fn fx_put64 b edit uchar 512 o ulong', b'fn fx_put64 b edit uchar 512 fx_gpu ulong')
assert BADFIX != FIX
BADLINE = b'line %d: error 10\n' % (FIX[:FIX.index(b'fn fx_put64 ')].count(b'\n') + 1)
TOC = (ROOT / 'src/toc.om').read_bytes()
for label, src, want in (('cabi-fixture', FIX, 0), ('cabi-param-then-later-fn', BADFIX, 10)):
    for mode in (b'L', b'M', b'V'):
        r = run(['sh', '-c', 'exec build/bridge 3< src/toc.om'], mode + src + f'\n{sha(TOC)} {sha(src)}\n'.encode())
        good = r.returncode == want and bool(r.stdout) == (want == 0) and (want == 0 or r.stderr.endswith(BADLINE))
        direct.append(dict(name=label, mode=mode.decode(), want=want, status=r.returncode, ok=good))
        if not direct[-1]['ok']: print('FAIL direct', direct[-1], r.stderr)

# Readonly library views: C const callers compile cleanly; Python takes immutable bytes for
# readonly uchar views only. Edit views stay mutable-only; lengths and element types stay checked.
LIB = b'fn pick a view uchar 4 to uchar\nret get a 2\nend\nfn poke a edit uchar 2 to void\nput a 0 7\nend\nfn wsum a view ulong 2 to ulong\nret add get a 0 get a 1\nend\n'
CCALL = b'#include "library.c"\nint main(void){static const uint8_t a[]={1,0,255,4};uint8_t m[]={1,2};uint64_t out=99;\nif(omega_pick(&out,a,4)||out!=255)return 1;if(omega_pick(&out,a,3)!=8)return 2;\nif(omega_poke(&out,m,2)||m[0]!=7||m[1]!=2)return 3;return omega_pick(&out,a,4);}\n'
PYCALL = b'''from library import omega_pick, omega_poke, omega_wsum
ro = b"\\x01\\x00\\xff\\x04"
assert omega_pick(ro, 4) == (0, 255)
assert omega_pick(bytearray(ro), 4) == (0, 255)
assert omega_pick(ro, 3) == (8, None) and omega_pick(ro[:3], 3) == (8, None)
assert omega_pick(ro, 4) == (0, 255) and ro == b"\\x01\\x00\\xff\\x04"
assert omega_pick(list(ro), 4) == (8, None) and omega_pick(memoryview(ro), 4) == (8, None)
m = bytearray(b"\\x01\\x02")
assert omega_poke(m, 2) == (0, 0) and m == bytearray(b"\\x07\\x02")
frozen = b"\\x01\\x02"
assert omega_poke(frozen, 2) == (8, None) and frozen == b"\\x01\\x02"
assert omega_wsum([1, 2], 2) == (0, 3) and omega_wsum(b"\\x01\\x02", 2) == (8, None)
'''
def library(emitter, label):
    out = {}
    (CTRL / 'library.om').write_bytes(LIB)
    for target in ('c', 'python'):
        d = CTRL / f'{label}-{target}'; d.mkdir(exist_ok=True)
        if emitter is None: emitted = ok(run(['tools/bridge', target, CTRL / 'library.om'])).stdout
        else: emitted = ok(run([emitter], (b'C' if target == 'c' else b'P') + LIB)).stdout
        (d / ('library.c' if target == 'c' else 'library.py')).write_bytes(emitted)
        if target == 'c':
            (d / 'caller.c').write_bytes(CCALL)
            cc = run(['gcc', *CFLAGS, d / 'caller.c', '-o', d / 'caller'])
            r = run([d / 'caller']) if cc.returncode == 0 else cc
        else:
            (d / 'caller.py').write_bytes(PYCALL)
            r = subprocess.run([sys.executable, 'caller.py'], cwd=d, capture_output=True, timeout=60)
        out[target] = (r.returncode, r.stderr[:300].decode(errors='replace'))
    return out
good = library(None, 'library')
for target in ('c', 'python'): control('readonly-library-caller', target, good[target][0] == 0, result=good[target])
for name, old, new, target in [
        ('python-view-refuses-bytes', '(edit==2 and type(p) is bytes)', '(False and type(p) is bytes)', 'python'),
        ('python-edit-accepts-bytes', '(edit==2 and type(p) is bytes)', '(type(p) is bytes)', 'python'),
        ('c-view-drops-const', 'fn viewqual k ulong to void\nif eq k 2', 'fn viewqual k ulong to void\nif eq k 99', 'c')]:
    e, ssha, esha = mutant_emitter(name, old, new)
    got = library(e, name)
    control(name, target, got[target][0] != 0, mutant_source_sha256=ssha, mutant_emitter_sha256=esha, result=got[target])

failed = sum(not r['ok'] for r in rows) + sum(not c['caught'] for c in controls) + sum(not x['ok'] for x in direct)
report = dict(seed_sha256=sha(pathlib.Path(SEED).read_bytes()), toc_sha256=sha(pathlib.Path('src/toc.om').read_bytes()),
              source_cases=len(cases), target_checks=len(rows), target_passed=sum(r['ok'] for r in rows),
              direct_refusals=len(direct), direct_passed=sum(x['ok'] for x in direct),
              controls=len(controls), controls_caught=sum(c['caught'] for c in controls), failed=failed,
              rows=rows, direct_rows=direct, control_rows=controls)
pathlib.Path('build/text-receipts.json').write_text(json.dumps(report, indent=2) + '\n')
print(f"text cases={len(cases)} target_checks={len(rows)} passed={report['target_passed']} direct={len(direct)} direct_passed={report['direct_passed']} controls={len(controls)} caught={report['controls_caught']} RC={int(bool(failed))}")
sys.exit(bool(failed))
