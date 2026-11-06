#!/usr/bin/env python3
"""Explicit draft-1049 profile: fused FMA and exact decimal lowering.

WolframLanguageEvaluator:
{Table[{w,3*w/8*256,w/8*256,3*w/8,w/8},{w,{32,64}}],2^20}
-> {{{32,3072,1024,12,4},{64,6144,2048,24,8}},1048576}.
Expected arithmetic is executed by the separately pinned seeded compiler.
"""
import hashlib
import itertools
import os
from pathlib import Path
import random
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PIN = "d89bdc08ca21ea9726f1117adc791f683287d3698ea112a9db5519df2e79aeec"
OMC = Path(os.environ["OMEGA_SEEDED_NEXT_OMC"])
assert hashlib.sha256(OMC.read_bytes()).hexdigest() == PIN


def run(cmd, data=None):
    p = subprocess.run([str(x) for x in cmd], input=data, capture_output=True, timeout=300)
    assert p.returncode == 0, (cmd, p.returncode, p.stderr.decode(errors="replace"))
    return p.stdout


def compile_c(code, path):
    source = path.with_suffix(".c")
    source.write_bytes(code)
    run([os.environ.get("CC", "cc"), "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", source, "-o", path])


def program(width, ilen, olen, stride, size):
    it = "uint" if width == 32 else "ulong"
    return f"""fn readword input view uchar {ilen} off ulong to {it}
x = {it} 0
for j ulong {size}
v = {it} get input add off j
shift = {it} mul j 8
x = or x shl v shift
end
ret x
end
fn word out edit uchar {olen} off ulong value {it} to void
for j ulong {size}
shift = {it} mul j 8
part = and shr value shift 255
put out add off j uchar part
end
ret
end
fn process input view uchar {ilen} output edit uchar {olen} to void
for i ulong 256
off = mul i {stride}
a = bitcast f{width} readword view input off
b = bitcast f{width} readword view input add off {size}
c = bitcast f{width} readword view input add off {size + size}
r = fma a b c
word output mul i {size} bitcast {it} r
end
ret
end
fn main to int
input = new uchar {ilen} 0
output = new uchar {olen} 0
more = true
while more
have = ulong 0
while lt have {ilen}
n = read 0 input have sub {ilen} have
if lt n 0
ret 9
end
if eq n 0
if ne have 0
ret 8
end
more = false
break
end
have = add have ulong n
end
if more
process view input output
sent = ulong 0
while lt sent {olen}
n = write 1 output sent sub {olen} sent
if le n 0
ret 7
end
sent = add sent ulong n
end
end
end
ret 0
end
"""


def main():
    with tempfile.TemporaryDirectory(prefix="omega-seeded-next-") as td:
        w = Path(td)
        for width, ilen, olen, stride, size in ((32, 3072, 1024, 12, 4), (64, 6144, 2048, 24, 8)):
            edges = ([0, 0x80000000, 1, 0x007fffff, 0x00800000, 0x3f800000, 0xbf800000, 0x7f7fffff,
                      0x7f800000, 0xff800000, 0x7f800001, 0x7fc12345, 0xff800001, 0xffc12345] if width == 32 else
                     [0, 0x8000000000000000, 1, 0xfffffffffffff, 0x10000000000000, 0x3ff0000000000000,
                      0xbff0000000000000, 0x7fefffffffffffff, 0x7ff0000000000000, 0xfff0000000000000,
                      0x7ff0000000000001, 0x7ff8000000012345, 0xfff0000000000001, 0xfff8000000012345])
            data = bytearray()
            for triple in itertools.product(edges, repeat=3):
                for bits in triple:
                    data.extend(bits.to_bytes(size, "little"))
            rng = random.Random(0x1049)
            for _ in range(1048576):
                for _ in range(3):
                    data.extend(rng.getrandbits(width).to_bytes(size, "little"))
            data.extend(bytes(-len(data) % ilen))
            source = w / f"fma{width}.om"
            source.write_text(program(width, ilen, olen, stride, size))
            oracle = w / f"oracle{width}"
            oracle.write_bytes(run([OMC], source.read_bytes()))
            oracle.chmod(0o755)
            expected = run([oracle], data)
            generated = run([ROOT / "tools/bridge-seeded", "--float-next", "c", source])
            header_source = w / f"fused{width}.om"
            header_source.write_text(f"fn fused a f{width} b f{width} c f{width} to f{width}\nret fma a b c\nend\n")
            assert run([ROOT / "tools/bridge-seeded", "--float-next", "h", header_source])
            host = w / f"host{width}"
            compile_c(generated, host)
            assert run([host], data) == expected, (width, "fma differential")
            opcode = b"fmadd %s0" if width == 32 else b"fmadd %d0"
            replacement = b"fmsub %s0" if width == 32 else b"fmsub %d0"
            assert generated.count(opcode) == 1
            mutant = w / f"mutant{width}"
            compile_c(generated.replace(opcode, replacement), mutant)
            assert run([mutant], data) != expected, (width, "FMA mutant survived")
            print(f"PASS fma f{width}: edge triples + 1048576 random triples, wrong-opcode mutant killed")
        # The copied #1024 table is independently checked by the Wolfram query
        # in omega-mv#1049 evidence/SEED-0/fma-exact-literals/oracle.wl.
        rows = [line.split() for line in (ROOT / "tests/seeded_next_literals.want").read_text().splitlines()]
        assert len(rows) == 512
        expected_bits = b"".join(int(bits, 16).to_bytes(8, "little") for bits, _, _ in rows)
        statements = []
        for index, (_, typ, decimal) in enumerate(rows):
            cast = "ulong bitcast uint" if typ == "f32" else "bitcast ulong"
            statements.append(f"word out {index * 8} {cast} {typ} {decimal}\n")
        source = w / "literals.om"
        source.write_text("""fn word out edit uchar 4096 off ulong value ulong to void
for j ulong 8
shift = mul j 8
part = and shr value shift 255
put out add off j uchar part
end
ret
end
fn main to int
out = new uchar 4096 0
""" + "".join(statements) + """n = write 1 out 0 4096
ret 0
end
""")
        oracle = w / "literals-oracle"
        oracle.write_bytes(run([OMC], source.read_bytes()))
        oracle.chmod(0o755)
        expected = run([oracle])
        assert expected == expected_bits, "compiler disagrees with verified 512-literal table"
        generated = run([ROOT / "tools/bridge-seeded", "--float-next", "c", source])
        host = w / "literals-host"
        compile_c(generated, host)
        assert run([host]) == expected
        literal = str(int.from_bytes(expected[:8], "little")).encode() + b"ULL"
        assert generated.count(literal) == 1
        mutant = w / "literals-mutant"
        compile_c(generated.replace(literal, b"0ULL"), mutant)
        assert run([mutant]) != expected
        print("PASS #1024 512 exact f32/f64 literal patterns and killed literal mutant")
        # A candidate compiler cannot be passed to the frozen e5 profile silently.
        env = dict(os.environ, OMEGA_SEEDED_OMC=str(OMC))
        p = subprocess.run([ROOT / "tools/bridge-seeded", "c", source], capture_output=True, env=env)
        assert p.returncode == 65 and not p.stdout and b"fingerprint mismatch" in p.stderr
        print("PASS candidate compiler refused by frozen e5 profile")
    print("SEEDED-NEXT PASS")


if __name__ == "__main__":
    main()
