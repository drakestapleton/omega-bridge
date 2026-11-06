"""Seeded-only internal binary32/binary64 differential and fail-closed controls.

The seeded omc executable is the reference: every case below compares its AArch64
output bytes with the generated C on this host and, when the cross tools exist, on
x86-64 under qemu-x86_64. Float constants are also checked against an exact
round-to-nearest-even decimal oracle written with fractions.Fraction.
No GPU, CUDA runtime, driver or hardware access.
"""
import fractions
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys

root = pathlib.Path(__file__).resolve().parents[1]
os.chdir(root)
b = root / 'build/seeded-float'
b.mkdir(parents=True, exist_ok=True)
seed = os.environ.get('OMEGA_SEEDED_OMC')
if not seed:
    sys.exit('NOT_RUN: set OMEGA_SEEDED_OMC to the pinned e5b32567 compiler')
x86 = shutil.which('x86_64-linux-gnu-gcc') and shutil.which('qemu-x86_64')

def run(args, data=None):
    return subprocess.run(list(map(str, args)), input=data, capture_output=True, timeout=120)

def checked(args, data=None):
    p = run(args, data)
    assert p.returncode == 0, (args, p.returncode, p.stderr)
    return p.stdout

def differential(name, source):
    """Native seeded executable bytes == generated C bytes (host and x86-64)."""
    f = b / (name + '.om')
    f.write_text(source)
    native = b / (name + '.native')
    native.write_bytes(checked([seed], source.encode()))
    native.chmod(0o755)
    expected = checked([native])
    c = b / (name + '.c')
    c.write_bytes(checked(['sh', 'tools/bridge-seeded', 'c', f]))
    checked(['gcc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', c, '-o', b / (name + '.host')])
    assert checked([b / (name + '.host')]) == expected, name
    if x86:
        checked(['x86_64-linux-gnu-gcc', '-static', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror',
                 c, '-o', b / (name + '.x86')])
        assert checked(['qemu-x86_64', b / (name + '.x86')]) == expected, name
    return f, c, expected

def nearest(text, frac, ebits):
    """Exact decimal -> IEEE binary bits, round to nearest, ties to even."""
    q = fractions.Fraction(text)
    sign = 1 if text.startswith('-') else 0
    q = abs(q)
    bias = (1 << (ebits - 1)) - 1
    if q == 0:
        return sign << (frac + ebits)
    e = q.numerator.bit_length() - q.denominator.bit_length()
    while fractions.Fraction(2) ** e > q:
        e -= 1
    while fractions.Fraction(2) ** (e + 1) <= q:
        e += 1
    e = max(e, 1 - bias)
    m = q * fractions.Fraction(2) ** (frac - e)
    n = m.numerator // m.denominator
    rest = m - n
    if rest > fractions.Fraction(1, 2) or (rest == fractions.Fraction(1, 2) and n % 2):
        n += 1
    if n == 1 << (frac + 1):
        n >>= 1
        e += 1
    field = 0 if n < 1 << frac else e + bias
    assert field < (1 << ebits) - 1, ('overflow fixture', text)
    return (sign << (frac + ebits)) | (field << frac) | (n & ((1 << frac) - 1))

io = '''fn w64 v ulong to ulong
out = new uchar 8 0
for i ulong 8
put out i uchar and shr v mul i 8 255
end
n = write 1 out 0 8
ret 0
end
fn w64s v long to ulong
if lt v 0
ret w64 sub 18446744073709551615 ulong neg add v 1
end
ret w64 ulong v
end
'''

def compares(x, y):
    s = 'c = ulong 0\n'
    for bit, op in enumerate(['eq', 'ne', 'lt', 'le', 'gt', 'ge']):
        s += f'if {op} {x} {y}\nc = or c {1 << bit}\nend\n'
    return s + 'r = w64 c\n'

def grouped(prefix, calls, size=40):
    s, names = '', []
    for g in range(0, len(calls), size):
        names.append(f'{prefix}{g // size}')
        s += f'fn {names[-1]} to ulong\n' + ''.join(f'r = {c}\n' for c in calls[g:g + size]) + 'ret 0\nend\n'
    return s, names

# 1. Arithmetic, comparisons, conversions and bitcasts over edge bit patterns.
F64 = [0, 1 << 63, 0x3ff0000000000000, 0xbff0000000000000, 0x3fb999999999999a, 1,
       0x000fffffffffffff, 0x0010000000000000, 0x7fefffffffffffff, 0x7ff0000000000000,
       0xfff0000000000000, 0x7ff8000000000000, 0x7ff4000000000001, 0xfff8000000000123,
       0x43e0000000000000, 0x43f0000000000000, 0xc3e0000000000000, 0x41dfffffffc00000,
       0x4340000000000001, 0x3fe0000000000000, 0xc08f400000000000, 0x47efffffe0000000,
       0x36a0000000000000, 0x380fffffffffffff, 0xc1e0000000200000]
F32 = [0, 1 << 31, 0x3f800000, 0xbf800000, 0x3dcccccd, 1, 0x007fffff, 0x00800000, 0x7f7fffff,
       0x7f800000, 0xff800000, 0x7fc00000, 0x7fa00001, 0xffc00123, 0x5f000000, 0x5f800000,
       0xdf000000, 0x4effffff, 0x3f000000, 0xcf000000, 0x4f000000]
SIGNED = [0, 1, -1, 9007199254740993, -9007199254740993, 9223372036854775807,
          -9223372036854775807, 16777217, -16777217, 2147483647, -2147483647]
source = io + '''fn f64ops a ulong b ulong to ulong
x = bitcast f64 a
y = bitcast f64 b
r = w64 bitcast ulong add x y
r = w64 bitcast ulong sub x y
r = w64 bitcast ulong mul x y
r = w64 bitcast ulong div x y
r = w64 bitcast ulong neg x
r = w64 bitcast ulong fabs x
r = w64 bitcast ulong fsqrt x
''' + compares('x', 'y') + '''ret 0
end
fn f32ops a uint b uint to ulong
x = bitcast f32 a
y = bitcast f32 b
r = w64 ulong bitcast uint add x y
r = w64 ulong bitcast uint sub x y
r = w64 ulong bitcast uint mul x y
r = w64 ulong bitcast uint div x y
r = w64 ulong bitcast uint neg x
r = w64 ulong bitcast uint fabs x
r = w64 ulong bitcast uint fsqrt x
''' + compares('x', 'y') + '''ret 0
end
fn f64cv a ulong to ulong
x = bitcast f64 a
r = w64 ulong x
r = w64s long x
r = w64s long int x
r = w64s long short x
r = w64s long byte x
r = w64 ulong uint x
r = w64 ulong ushort x
r = w64 ulong uchar x
r = w64 ulong bitcast uint f32 x
r = w64 bitcast ulong mul x 0.5
r = w64 bitcast ulong f64 a
r = w64 ulong bitcast uint f32 a
r = w64s bitcast long x
ret 0
end
fn f32cv a uint to ulong
x = bitcast f32 a
r = w64 bitcast ulong f64 x
r = w64 ulong x
r = w64s long x
r = w64s long int x
r = w64 ulong uint x
r = w64 ulong bitcast uint f32 a
r = w64 ulong bitcast uint sub x 1.5
ret 0
end
fn sgn s long to ulong
r = w64 bitcast ulong f64 s
r = w64 ulong bitcast uint f32 s
r = w64 bitcast ulong bitcast f64 s
ret 0
end
fn lit to ulong
r = w64 bitcast ulong f64 1
r = w64 bitcast ulong f64 -1
r = w64 bitcast ulong f64 9007199254740993
r = w64 bitcast ulong f64 9223372036854775807
r = w64 bitcast ulong f64 -9223372036854775807
r = w64 ulong bitcast uint f32 16777217
r = w64 ulong bitcast uint f32 -3
ret 0
end
'''
calls = [f'f64ops {a} {c}' for a in F64 for c in F64] + [f'f32ops {a} {c}' for a in F32 for c in F32]
calls += [f'f64cv {a}' for a in F64] + [f'f32cv {a}' for a in F32] + [f'sgn {s}' for s in SIGNED] + ['lit']
groups, names = grouped('g', calls)
source += groups + 'fn main to int\n' + ''.join(f'r = {n}\n' for n in names) + 'ret 0\nend\n'
f, c, expected = differential('ops', source)
records = (len(F64) ** 2) * 8 + (len(F32) ** 2) * 8 + len(F64) * 13 + len(F32) * 7 + len(SIGNED) * 3 + 7
assert len(expected) == 8 * records, (len(expected), records)
# Each square-root width is exercised on both hosts above and has an independent mutant.
sqrt_text = c.read_text()
for width in (32, 64):
    site = f'case 20:z=o_sqrt{width}(x);break;'
    assert sqrt_text.count(site) == 1
    bad = b / f'sqrt{width}-mutant.c'
    bad.write_text(sqrt_text.replace(site, 'case 20:z=x;break;'))
    exe = b / f'sqrt{width}-mutant'
    checked(['gcc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', bad, '-o', exe])
    assert checked([exe]) != expected, ('sqrt mutant survived', width)
    print(f'PASS killed fsqrt{width} mutant')
# Integer literals under a float conversion are typed long and rounded to nearest even (omc SCVTF).
lits = [struct.pack('<d', float(v)) for v in (1, -1, 9007199254740993, 9223372036854775807, -9223372036854775807)]
lits += [struct.pack('<f', float(v)) + bytes(4) for v in (16777217, -3)]
assert expected[-56:] == b''.join(lits), expected[-56:].hex()
for target in ['python']:
    p = run(['sh', 'tools/bridge-seeded', target, f])
    assert p.returncode != 0 and not p.stdout
p = run(['sh', 'tools/bridge', 'c', f])
assert p.returncode != 0 and not p.stdout
# Compile-time arithmetic-mode refusal is not an ignored warning.
p = run(['gcc', '-std=gnu11', '-O2', '-ffast-math', c, '-o', b / 'unsafe'])
assert p.returncode != 0 and b'fast math' in p.stderr

# 2. A constant table beyond the former 32/99 limits, emitted bit-exactly. The significant digits of a
# float literal must fit in 2^63-1 (omc and the converter: error 8), so long literals are kept to 19 digits.
D = ['0.1', '-0.0', '1.0', '3.141592653589793', '2.2250738585072014e-308', '4.9406564584124654e-324',
     '2.225073858507201e-308', '1.7976931348623157e308', '9007199254740993.0', '0.30000000000000004',
     '1.0e23', '2.2250738585072011e-308', '2.4703282292062327e-324', '2.4703282292062328e-324',
     '1.7976931348623158e308', '123456789012345678.9e11', '0.6931471805599453',
     '1.5707963267948966', '-2.5e-1', '0.1000000000000000055']
for k in range(len(D), 100):
    D.append(('-' if k % 3 == 0 else '') + f'{(k * 7919) % 100000}.{(k * 104729) % 1000000:06d}e{(k % 61) - 30}')
S = ['0.1', '5.9604645e-8', '3.4028235e38', '1.4e-45', '7.0e-46', '7.1e-46', '1.17549435e-38',
     '16777217.0', '16777219.0', '-2.5', '0.0', '-0.0', '3.4028235677e38', '0.33333334',
     '1.0000001', '2.7182817']
for k in range(len(S), 30):
    S.append(('-' if k % 2 else '') + f'{(k * 31337) % 10000}.{(k * 7) % 1000:03d}e{(k % 21) - 10}')
consts = 'const NI ulong 7\nconst NS long -3\n'
consts += ''.join(f'const D{i} f64 {t}\n' for i, t in enumerate(D))
consts += ''.join(f'const S{i} f32 {t}\n' for i, t in enumerate(S))
calls = [f'w64 bitcast ulong D{i}' for i in range(len(D))] + [f'w64 ulong bitcast uint S{i}' for i in range(len(S))]
calls += ['w64 NI', 'w64s NS', 'w64 bitcast ulong mul D3 D1', 'w64 ulong bitcast uint add S0 S14']
groups, names = grouped('k', calls)
source = consts + io + groups + 'fn main to int\n' + ''.join(f'r = {n}\n' for n in names) + 'ret 0\nend\n'
f, c, expected = differential('consts', source)
words = [int.from_bytes(expected[i:i + 8], 'little') for i in range(0, len(expected), 8)]
oracle = [nearest(t, 52, 11) for t in D] + [nearest(t, 23, 8) for t in S]
# The converter reproduces omc e5b32567 bit for bit. omc misrounds two of these literals by one ulp
# (aien-dev/omega-mv#1024, checked against an exact rational oracle); any other difference, or a
# change in these two, fails.
OMC_MISROUNDED = {'2.4703282292062328e-324': 0, '6816.702656e-27': 0x3b207b55a6d4a12f}
for t, w, o in zip(D + S, words, oracle):
    if t in OMC_MISROUNDED:
        assert w == OMC_MISROUNDED[t] and abs(w - o) == 1, (t, hex(w), hex(o))
    else:
        assert w == o, (t, hex(w), hex(o))
assert all(t in D for t in OMC_MISROUNDED)
assert words[len(oracle):len(oracle) + 2] == [7, (1 << 64) - 3]
# Negative control: a one-ulp change to one emitted constant is detected.
text = c.read_text()
lit = str(oracle[0])
assert lit + 'ULL' in text, 'constant not emitted as its exact bit pattern'
bad = b / 'consts-mutant.c'
bad.write_text(text.replace(lit + 'ULL', str(oracle[0] + 1) + 'ULL', 1))
checked(['gcc', '-std=gnu11', '-O2', '-Wall', '-Wextra', '-Werror', bad, '-o', b / 'consts-mutant'])
assert checked([b / 'consts-mutant']) != expected

# 3. Fail-closed converter checks (seeded C frontend only, after the seeded omc accepts).
for name, body in {
    'f64_array': 'fn root x view f64 2 to uint\nret 0\nend\n',
}.items():
    f = b / (name + '.om')
    f.write_text(body)
    for target in ['c', 'h']:
        p = run(['sh', 'tools/bridge-seeded', target, f])
        assert p.returncode != 0 and not p.stdout, (name, target, p.stderr)
# Converter-level semantic refusals with their exact error codes (input straight to the converter).
# Each case is also compiled by the seeded omc: where omc refuses, the converter reports omc's code;
# where omc accepts, the converter's refusal must be a capability (24) or capacity (14) code.
many = ''.join(f'const C{i} f64 1.5\n' for i in range(1025)) + 'fn root to ulong\nret 0\nend\n'
for name, body, code in [
    ('int_literal_f64', 'const K f64 1\nfn root to ulong\nret 0\nend\n', 16),
    ('float_literal_ulong', 'const K ulong 1.0\nfn root to ulong\nret 0\nend\n', 16),
    ('suffix_mismatch', 'const K f64 1.0f32\nfn root to ulong\nret 0\nend\n', 16),
    ('suffix_const', 'const K f64 1.0f64\nfn root to ulong\nret 0\nend\n', 16),
    ('f32_overflow', 'const K f32 3.4028236e38\nfn root to ulong\nret 0\nend\n', 8),
    ('f64_overflow', 'const K f64 1.7976931348623159e308\nfn root to ulong\nret 0\nend\n', 8),
    ('float_length', 'const K f64 4.0\nfn root to ulong\na = new uchar K 0\nret len a\nend\n', 16),
    ('float_rem', 'fn root a ulong to ulong\nx = bitcast f64 a\ny = rem x x\nret bitcast ulong y\nend\n', 7),
    ('float_xor', 'fn root a uint to uint\nx = bitcast f32 a\ny = xor x x\nret bitcast uint y\nend\n', 7),
    ('float_shift_count', 'fn root a ulong to ulong\nx = bitcast f64 a\nret shl a x\nend\n', 24),
    ('int_literal_operand', 'fn root a ulong to ulong\nx = bitcast f64 a\ny = add x 1\nret bitcast ulong y\nend\n', 7),
    ('int_literal_left', 'fn root a ulong to ulong\nx = bitcast f64 a\ny = mul 2 x\nret bitcast ulong y\nend\n', 7),
    ('int_literal_long_range', 'fn root to ulong\ny = f64 9223372036854775808\nret bitcast ulong y\nend\n', 8),
    ('untyped_float', 'fn root a ulong to ulong\nx = bitcast f64 a\ny = add 1.0 x\nret bitcast ulong y\nend\n', 24),
    ('bitcast_int_f32', 'fn root a int to ulong\nx = bitcast f32 a\nret 0\nend\n', 24),
    ('bitcast_ulong_f32', 'fn root a ulong to ulong\nx = bitcast f32 a\nret 0\nend\n', 7),
    ('bitcast_bool_f64', 'fn root a ulong to ulong\nx = bitcast f64 a\ny = bitcast bool x\nret 0\nend\n', 7),
    ('bool_float', 'fn root a ulong to ulong\nx = bitcast f64 a\ny = bool x\nret 0\nend\n', 9),
    ('float_of_bool', 'fn root to ulong\nq = true\ny = f64 q\nret 0\nend\n', 7),
    ('fabs_int', 'fn root a ulong to ulong\nret fabs a\nend\n', 7),
    ('long_significand', 'const K f64 9223372036854775808.0\nfn root to ulong\nret 0\nend\n', 8),
    ('consts_1025', many, 14),
]:
    p = run(['build/bridge'], ('D' + body).encode())
    assert p.returncode != 0 and not p.stdout, (name, p.returncode)
    assert re.search(rb'error ' + str(code).encode() + rb'\b', p.stderr), (name, p.stderr)
    o = run([seed], (body + 'fn main to int\nret 0\nend\n').encode())
    assert o.returncode == code if o.returncode else code in (14, 24), (name, o.returncode, code)
print('PASS seeded binary32/binary64 byte differential (native/C' + ('/x86' if x86 else '') +
      ', %d constants vs exact oracle, one-ulp mutant detected); baseline/Python/f64-array/'
      'converter refusals' % (len(D) + len(S) + 2) + ('' if x86 else '; x86 NOT_RUN'))
