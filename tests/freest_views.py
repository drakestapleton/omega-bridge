#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
"""Host-only freestanding runtime-view ABI, differential, import and mutation gates."""
import ctypes as C
import os
from pathlib import Path
import random
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
CC = os.environ.get('CC', 'cc')
NM = os.environ.get('NM', 'nm')
U = C.c_uint64
P = C.c_void_p


def run(args, **kw):
    p = subprocess.run([str(a) for a in args], capture_output=True, **kw)
    assert p.returncode == 0, (args, p.returncode, p.stdout, p.stderr)
    return p.stdout


def emit(src, mode='c', hosted=False, runtime=True):
    tool = 'bridge-seeded' if hosted else 'bridge-freest'
    args = [ROOT / 'tools' / tool]
    if hosted and runtime:
        args.append('--runtime-views')
    return run([*args, mode, src])


def build(t, name, code, opt='2', freest=True, compiler=CC, load=True):
    src = t / (name + '.c')
    obj = t / (name + '.o')
    lib = t / (name + '.so')
    src.write_bytes(code)
    flags = ['-std=gnu11', '-O' + opt, '-Wall', '-Wextra', '-Werror',
             '-ffp-contract=off', '-fPIC']
    if freest:
        flags += ['-ffreestanding', '-fno-builtin', '-fno-stack-protector']
    run([compiler, *flags, '-c', src, '-o', obj])
    if freest:
        # Allowed undefined symbol set is EMPTY, not a libc/compiler-helper allowlist.
        imports = run([NM, '-u', obj]).strip()
        assert not imports, (obj, imports)
        sections = run(['readelf', '-SW', obj])
        assert b'.tdata' not in sections and b'.tbss' not in sections
        assert b'__int128' not in code and b'_Thread_local' not in code
        assert b'setjmp' not in code and b'<unistd.h>' not in code
    run([compiler, '-shared', *(['-nostdlib'] if freest else []), obj, '-o', lib])
    return C.CDLL(str(lib)) if load else None


def fn(lib, name, params, result=U):
    f = getattr(lib, 'omega_' + name)
    f.argtypes = [C.POINTER(result), *params]
    f.restype = C.c_uint32
    return f


def filled(f, typ, length, count, value):
    # Extra accessible elements are canaries: a one-past mutant cannot fault the harness.
    data = (typ * 68)(*([17] * 68))
    out = U(29)
    status = f(C.byref(out), data, length, count, value)
    return status, out.value, bytes(data)


def compare(f, g, typ, length, count, value):
    a, b = filled(f, typ, length, count, value), filled(g, typ, length, count, value)
    assert a == b, (length, count, value, a[:2], b[:2])
    return a


def attention(t, name, typ, scalar):
    src = ROOT / 'tests/freest-fixtures' / (name + '.om')
    code = emit(src)
    assert code == emit(src), 'C emission is not byte-stable'
    header = emit(src, 'h')
    assert header == emit(src, 'h'), 'header emission is not byte-stable'
    (t / (name + '.h')).write_bytes(header)
    hosted = build(t, name + '-host', emit(src, hosted=True), freest=False)
    g = fn(hosted, 'av_' + name.removeprefix('attn_'), [P, U, U, scalar])
    rng = random.Random(76)
    for opt in ('0', '2'):
        lib = build(t, name + '-free-' + opt, code, opt)
        f = fn(lib, 'av_' + name.removeprefix('attn_'), [P, U, U, scalar])
        for length in (0, 1, 63, 64):
            for count in (0, 1, length, 65):
                result = compare(f, g, typ, length, count, 3)
                assert result[0] == (0 if count <= length else 3)
                if result[0]:
                    assert result[1] == 29, 'result was committed after refusal'
        for _ in range(200):
            compare(f, g, typ, rng.randrange(65), rng.randrange(67), rng.randrange(256))
        # Empty NULL is valid; nonempty NULL, misalignment, wrap, overflow and
        # result overlap refuse before execution. All are compared with hosted.
        for ptr, length in ((None, 0), (None, 1), (P(1), 1),
                            (P(U(-1).value), 1), (P(8), U(-1).value)):
            x, y = U(29), U(29)
            assert f(C.byref(x), ptr, length, 0, 3) == g(C.byref(y), ptr, length, 0, 3)
            assert x.value == y.value
        for h in (f, g):
            assert h(None, None, 0, 0, 3) == 32
            assert h(C.cast(P(1), C.POINTER(U)), None, 0, 0, 3) == 32
            out = U(29)
            assert h(C.byref(out), C.byref(out), 1, 0, 3) == 32
        print('PASS', name, 'O' + opt, 'hosted differential, boundaries, ABI refusals; nm -u empty; no TLS')
    return code


PROBE = '''om2
note SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
fn loadval d view ulong * i ulong to ulong
ret get d i
end
fn probe d edit ulong * a ulong b ulong op uint to ulong
if eq op 0
ret get d a
end
if eq op 1
put d a b
ret 0
end
if eq op 2
ret ulong uchar a
end
if eq op 3
r = loadval d a
put d 0 99
ret r
end
if eq op 4
while true bound 1
put d 0 b
end
ret 0
end
if eq op 5
ret div a b
end
if eq op 6
ret shl a b
end
if eq op 7
ret ulong add long a long b
end
ret len d
end
'''


def probe_cases(f):
    answer = []
    for a, b, op, expected in ((0, 0, 0, 0), (1, 0, 0, 3), (1, 99, 1, 3),
                               (256, 0, 2, 5), (1, 0, 3, 3), (0, 41, 4, 4),
                               (1, 0, 5, 2), (1, 64, 6, 7),
                               (9223372036854775807, 1, 7, 1)):
        d, out = (U * 2)(17, 23), U(29)
        rc = f(C.byref(out), d, 1, a, b, op)
        assert rc == expected, (a, b, op, rc, expected)
        if rc:
            assert out.value == 29
        if op == 3:
            assert list(d) == [17, 23], 'a nested refusal did not stop subsequent writes'
        if op == 1:
            assert d[1] == 23, 'one-past store touched a canary'
        answer.append((rc, out.value, bytes(d)))
    return answer


def probes(t):
    src = t / 'probe.om'
    src.write_text(PROBE)
    code = emit(src)
    hosted = build(t, 'probe-host', emit(src, hosted=True), freest=False)
    args = [P, U, U, U, C.c_uint32]
    g = fn(hosted, 'probe', args)
    want = probe_cases(g)
    for opt in ('0', '2'):
        lib = build(t, 'probe-free-' + opt, code, opt)
        assert probe_cases(fn(lib, 'probe', args)) == want
    print('PASS explicit refusal codes 1/2/3/4/5/7; nested unwind and partial-write state match hosted')
    return src, args


def arithmetic(t):
    rng = random.Random(76)
    # Bounds are the exact Wolfram table recorded in the evidence README.
    for ty, vals in (
            ('uchar', (0, 1, 127, 128, 255)),
            ('ushort', (0, 1, 32767, 32768, 65535)),
            ('uint', (0, 1, 2147483647, 2147483648, 4294967295)),
            ('ulong', (0, 1, 9223372036854775807, 9223372036854775808, 18446744073709551615)),
            ('byte', (0, 1, 127, U(-1).value, U(-128).value)),
            ('short', (0, 1, 32767, U(-1).value, U(-32768).value)),
            ('int', (0, 1, 2147483647, U(-1).value, U(-2147483648).value)),
            ('long', (0, 1, 9223372036854775807, U(-1).value, U(-9223372036854775808).value))):
        lines = ['om2', f'fn arith d view ulong * a {ty} b {ty} op uint to {ty}']
        for i, op in enumerate(('add', 'sub', 'mul', 'div', 'rem', 'shl', 'shr',
                                'eq', 'ne', 'lt', 'le', 'gt', 'ge', 'and', 'or', 'xor')):
            lines += [f'if eq op {i}']
            if op in ('eq', 'ne', 'lt', 'le', 'gt', 'ge'):
                lines += [f'if {op} a b', 'ret 1', 'end', 'ret 0']
            else:
                lines += [f'ret {op} a b']
            lines += ['end']
        lines += [f'if eq op 16', 'ret neg a', 'end', 'ret not a', 'end', '']
        src = t / (ty + '.om')
        src.write_text('\n'.join(lines))
        g = fn(build(t, ty + '-host', emit(src, hosted=True), freest=False),
               'arith', [P, U, U, U, C.c_uint32])
        f = fn(build(t, ty + '-free', emit(src)), 'arith', [P, U, U, U, C.c_uint32])
        pairs = [(a, b) for a in vals for b in vals]
        # Native canonical-bit ABI validation also gets arbitrary invalid scalars.
        pairs += [(rng.getrandbits(64), rng.getrandbits(64)) for _ in range(200)]
        ctype = {'uchar': C.c_uint8, 'ushort': C.c_uint16, 'uint': C.c_uint32,
                 'ulong': U, 'byte': C.c_int8, 'short': C.c_int16,
                 'int': C.c_int32, 'long': C.c_int64}[ty]
        pairs += [(U(ctype(rng.getrandbits(64)).value).value,
                   U(ctype(rng.getrandbits(64)).value).value) for _ in range(200)]
        for a, b in pairs:
            for op in range(18):
                x, y = U(29), U(29)
                fr, gr = f(C.byref(x), None, 0, a, b, op), g(C.byref(y), None, 0, a, b, op)
                assert (fr, x.value) == (gr, y.value), (ty, a, b, op, fr, gr, x.value, y.value)
    print('PASS integer arithmetic/casts: randomized and canonical min/max pairs, all widths, hosted differential')


def float_views(t):
    source = '''om2
fn flt d edit f32 * q view f32 4 i ulong to f32
x = get q i
put d i add x 1.0f32
ret get d i
end
'''
    src = t / 'float.om'
    src.write_text(source)
    g = fn(build(t, 'float-host', emit(src, hosted=True), freest=False), 'flt',
           [P, U, P, U, U], C.c_float)
    code = emit(src)
    for opt in ('0', '2'):
        f = fn(build(t, 'float-free-' + opt, code, opt), 'flt', [P, U, P, U, U], C.c_float)
        for length in (0, 1, 4):
            for i in (0, 1, 3, 4):
                x, y = C.c_float(17), C.c_float(17)
                a, b = (C.c_float * 5)(1, 2, 3, 4, 5), (C.c_float * 5)(1, 2, 3, 4, 5)
                q = (C.c_float * 4)(1, 2, 3, 4)
                fr = f(C.byref(x), a, length, q, 4, i)
                gr = g(C.byref(y), b, length, q, 4, i)
                assert (fr, bytes(x), bytes(a)) == (gr, bytes(y), bytes(b))
        # A fixed view is a capacity: shorter is valid; capacity+1 refuses 32.
        for length in (0, 1, 4, 5):
            for h in (f, g):
                out = C.c_float(17)
                assert h(C.byref(out), None, 0, None, length, 0) == (3 if length == 0 else 32)
    print('PASS f32 borrowed/fixed-capacity views and scalar result ABI; O0/O2 import-free')


def reference_views(t):
    # Reuse the independent hosted-profile C oracle. Synthetic pointers in this
    # oracle test range validation without ever dereferencing synthetic storage.
    import seeded_runtime_views as reference
    for typ in ('uchar', 'ushort', 'uint', 'ulong', 'f32'):
        for unsized in (False, True):
            src = t / 'reference.om'
            source = reference.unit(typ, unsized)
            src.write_text(source if unsized else 'om2\n' + source)
            code, header = emit(src), emit(src, 'h')
            cap = 0 if unsized else 256
            name = 'reference-' + typ + ('-unsized' if unsized else '-fixed')
            for compiler, runner, arch in (
                    (CC, (), 'host'),
                    ('x86_64-linux-gnu-gcc',
                     (os.environ.get('QEMU_X86_64', 'qemu-x86_64'),
                      '-L', '/usr/x86_64-linux-gnu'), 'x86-EMULATED')):
                for opt in ('0', '2'):
                    build(t, name + '-' + arch + '-' + opt, code, opt,
                          compiler=compiler, load=False)
                reference.execute(code, header, t, typ, cap, name + '-' + arch,
                                  compiler, runner)
            print('PASS', name, 'independent ABI oracle: NULL, max extent, aliases, bounds; host and x86 EMULATED')


def refusals(t):
    # Valid seeded Omega, but part is not lowered by this converter. No profile retry.
    src = t / 'unsupported.om'
    src.write_text('om2\nfn callee d view ulong * to ulong\nret len d\nend\n'
                   'fn caller d view ulong * to ulong\nret callee part d 0 len d\nend\n')
    assert run([os.environ['OMEGA_SEEDED_OMC']], input=src.read_bytes())
    for mode in ('c', 'h'):
        p = subprocess.run([ROOT / 'tools/bridge-freest', mode, src], capture_output=True)
        assert p.returncode != 0 and not p.stdout, (mode, p.returncode, p.stdout)
    print('PASS unsupported part capability: seed admits; freest c/h refuse with empty stdout')


def mutants(t, src, args):
    original = (ROOT / 'src/toc.om').read_text()
    changes = (
        ('get-bound', 'if(i>=n)return fs_error(fs,3);', 'if(i>n)return fs_error(fs,3);'),
        ('put-bound', 'if(i>=n){fs_error(fs,3);return;}', 'if(i>n){fs_error(fs,3);return;}'),
        ('narrow-check', '||!o_valid(t,a)', '||0'),
        ('nested-unwind', ');if(fs->code)goto fs_fail;fs_value;', ');if(0)goto fs_fail;fs_value;'),
        ('status', ');return fs->code;', ');return 0;'),
        ('loop-status', 'fs->code=(c);goto fs_fail;', 'fs->code=1;goto fs_fail;'),
    )
    for name, old, new in changes:
        assert original.count(old) == 1, (name, original.count(old))
        mutated = original.replace(old, new)
        converter = t / ('converter-' + name)
        converter.write_bytes(run([os.environ['OMEGA_SEED']], input=mutated.encode()))
        converter.chmod(0o755)
        code = run([converter], input=b'W' + src.read_bytes())
        lib = build(t, 'mutant-' + name, code)
        try:
            probe_cases(fn(lib, 'probe', args))
        except AssertionError:
            print('PASS killed emitter mutant', name)
        else:
            raise AssertionError('survived emitter mutant ' + name)


def pack_case(f, pn=32, an=32, alias=False, result_alias=False):
    p, a, out = (U * 40)(*([17] * 40)), (C.c_uint32 * 40)(*([41] * 40)), U(99)
    before = bytes(p), bytes(a)
    result = C.cast(p, C.POINTER(U)) if result_alias else C.byref(out)
    rc = f(result, p, pn, p if alias else a, an, 0, 0)
    if pn != 32 or an != 32 or alias or result_alias:
        assert rc == 32, ('fixed-view admission', pn, an, alias, result_alias, rc)
        assert out.value == 99 and (bytes(p), bytes(a)) == before
    else:
        assert rc == 0 and out.value == 0
    return rc, out.value, bytes(p), bytes(a)


def fixed_profile(t):
    src = ROOT / 'tests/freest-fixtures/attn_args.om'
    code = emit(src)
    assert code == emit(src) and emit(src, 'h') == emit(src, 'h')
    hosted = build(t, 'fixed-args-host', emit(src, hosted=True, runtime=False), freest=False)
    params = [P, U, P, U, U, U]
    g = fn(hosted, 'av_pack', params)
    for opt in ('0', '2'):
        f = fn(build(t, 'fixed-args-free-' + opt, code, opt), 'av_pack', params)
        assert pack_case(f, pn=31) == pack_case(g, pn=31)
        for pn in (0, 1, 31, 32, 33):
            for an in (31, 32, 33):
                assert pack_case(f, pn, an) == pack_case(g, pn, an)
        assert pack_case(f, alias=True) == pack_case(g, alias=True)
        assert pack_case(f, result_alias=True) == pack_case(g, result_alias=True)
    print('PASS fixed declared counts: attn_args p[31]/p[33] refuse 32 before writes; fixed aliases/result unchanged; hosted default differential')


def runtime_aliases(t):
    src = ROOT / 'tests/freest-fixtures/attn_buf.om'
    params = [P, U, P, U, U]
    g = fn(build(t, 'copy-alias-host', emit(src, hosted=True), freest=False), 'av_copy', params)
    def call(f, sn, dn, n, offset, overlap=False, wrap=False, empty=False):
        bank, out = (C.c_ubyte * 64)(*range(64)), U(99)
        before = bytes(bank)
        result = C.cast(bank, C.POINTER(U)) if overlap else C.byref(out)
        s = None if empty else P(C.c_uint64(-2).value) if wrap else bank
        d = None if empty else C.byref(bank, offset)
        rc = f(result, s, sn, d, dn, n)
        if rc == 32:
            assert bytes(bank) == before
        if rc:
            assert out.value == 99
        return rc, out.value, bytes(bank)
    cases = (
        ((0, 0, 0, 0), {'empty': True}, 0),
        ((16, 16, 16, 1), {}, 32),
        ((16, 16, 16, 16), {}, 0),
        ((8, 8, 8, 16), {'overlap': True}, 32),
        ((3, 3, 3, 16), {'wrap': True}, 32),
        ((2, 2, 3, 16), {}, 3),
    )
    for opt in ('0', '2'):
        f = fn(build(t, 'copy-alias-free-' + opt, emit(src), opt), 'av_copy', params)
        for args, kw, expected in cases:
            actual, reference = call(f, *args, **kw), call(g, *args, **kw)
            assert actual == reference and actual[0] == expected
    print('PASS runtime copy: overlap/result aliases/wrapping refuse32; adjacent ranges pass; bounds3 retains partial writes and result')


def fixed_mutant(t):
    original = (ROOT / 'src/toc.om').read_text()
    old = 'uint64_t z=t==11?4:t==12?8:o_width(t)/8;return p&&n==want&&'
    new = 'uint64_t z=t==11?4:t==12?8:o_width(t)/8;return p&&(want||1)&&'
    runtime = next(line for line in original.splitlines() if line.startswith('text fsrun '))
    assert runtime.count(old) == 1
    mutated = original.replace(runtime, runtime.replace(old, new))
    converter = t / 'converter-fixed-extent'
    converter.write_bytes(run([os.environ['OMEGA_SEED']], input=mutated.encode()))
    converter.chmod(0o755)
    src = ROOT / 'tests/freest-fixtures/attn_args.om'
    code = run([converter], input=b'W' + src.read_bytes())
    f = fn(build(t, 'mutant-fixed-extent', code), 'av_pack', [P, U, P, U, U, U])
    try:
        pack_case(f, pn=31)
    except AssertionError:
        print('PASS killed emitter mutant fixed-extent-check')
    else:
        raise AssertionError('survived fixed-extent-check mutant')


def main():
    assert not os.environ.get('FREEST_RUNNER'), 'ctypes differential runs on the host only'
    with tempfile.TemporaryDirectory(prefix='bridge-freest-views-') as td:
        t = Path(td)
        fixed_profile(t)
        runtime_aliases(t)
        fixed_mutant(t)
        attention(t, 'attn_set', C.c_ubyte, C.c_uint64)
        attention(t, 'attn_fill', C.c_uint32, C.c_uint64)
        src, args = probes(t)
        arithmetic(t)
        float_views(t)
        reference_views(t)
        refusals(t)
        mutants(t, src, args)
    print('FREEST-VIEWS PASS')


if __name__ == '__main__':
    main()
