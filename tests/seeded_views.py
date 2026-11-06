#!/usr/bin/env python3
"""Bit-exact seeded typed views/arrays, public float ABI and refusal/mutant controls.

Pinned source semantics: omega-mv e5b32567 seed/omc/omc.om twid/tlog,
ldop/stop, fintr; OMEGESE.md 9.3/9.4 and Float values.
WolframLanguageEvaluator: {2^16,2^20,2^32-1} -> {65536,1048576,4294967295}.
Expected floating results come from executing the pinned compiler, never Python FP.
"""
import ctypes as C
import hashlib
import os
from pathlib import Path
import random
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PIN = "2c82480596bbdc50cda9626866209ef662d5834f278f839ff4ce0250c495029f"
OMC = Path(os.environ["OMEGA_SEEDED_OMC"])
assert hashlib.sha256(OMC.read_bytes()).hexdigest() == PIN


def run(cmd, data=None, ok=0):
    p = subprocess.run([str(x) for x in cmd], input=data, capture_output=True, timeout=300)
    assert p.returncode == ok, (cmd, p.returncode, p.stderr.decode(errors="replace"))
    return p.stdout


def convert(src, mode="c"):
    with tempfile.TemporaryDirectory(prefix="omega-seeded-source-") as td:
        path = Path(td) / "unit.om"
        path.write_text(src)
        return run([ROOT / "tools/bridge-seeded", mode, path])


def cc(src, out, shared=False, compiler=None):
    p = out.with_suffix(".c")
    p.write_bytes(src)
    flags = ["-shared", "-fPIC", "-DOMEGA_LIBRARY"] if shared else []
    run([compiler or os.environ.get("CC", "cc"), "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", *flags, p, "-o", out])


def storage_codegen(generated, work):
    """Use the emitted helpers, not hand-written stand-ins, for the GCC -O2 regression."""
    compiler = os.environ.get("CC", "cc")
    if "aarch64" not in run([compiler, "-dumpmachine"]).decode():
        print("NOT_RUN fixed-width AArch64 codegen: CC is not an AArch64 compiler")
        return

    def violations(code, name):
        lines = code.decode().splitlines()
        helpers = []
        for prefix in ("static unsigned o_width(", "static __int128 o_value(",
                       "static uint64_t o_norm(", "static uint64_t o_get(", "static void o_put("):
            selected = [line for line in lines if line.startswith(prefix)]
            assert len(selected) == 1, prefix
            helpers.extend(selected)
        probes = []
        for typ in (3, 4, 5):
            probes.append(f"uint64_t probe_load{typ}(const void*p,uint64_t n,uint64_t i)"
                          f"{{return o_get(p,n,i,{typ});}}")
            probes.append(f"void probe_store{typ}(void*p,uint64_t n,uint64_t i,uint64_t v)"
                          f"{{o_put(p,n,i,v,{typ});}}")
        source = work / (name + ".c")
        assembly = source.with_suffix(".s")
        source.write_text("#include <stdint.h>\n"
                          "void o_trap(int) __attribute__((noreturn));\n"
                          + "\n".join(helpers + probes) + "\n")
        run([compiler, "-O2", "-S", source, "-o", assembly])
        text = assembly.read_text()
        bad = []
        for typ, bits in ((3, 16), (4, 32), (5, 64)):
            for operation, instruction in (("load", "ldr"), ("store", "str")):
                symbol = f"probe_{operation}{typ}"
                match = re.search(rf"(?ms)^{symbol}:\n(.*?)^\s*\.size\s+{symbol},", text)
                assert match, ("missing assembly function", symbol)
                body = match.group(1)
                opcode = instruction + ("h" if bits == 16 else "")
                register = "x" if bits == 64 else "w"
                if (len(re.findall(rf"(?m)^\s*{opcode}\s+{register}\d+,", body)) != 1
                        or re.search(r"\b(?:ldrb|strb)\b", body)):
                    bad.append(symbol)
        return bad

    assert not violations(generated, "storage-codegen"), "fixed-width accesses were not scalarized"
    # Restore the reported byte loop: the assembly contract must reject it.
    copies = (b"if(w==8)v=b[0];else if(w==16){uint16_t x;__builtin_memcpy(&x,b,2);v=x;}"
              b"else if(w==32){uint32_t x;__builtin_memcpy(&x,b,4);v=x;}"
              b"else if(w==64)__builtin_memcpy(&v,b,8);")
    assert generated.count(copies) == 1
    loop = b"for(unsigned j=0;j<w/8;j++)v|=(uint64_t)b[j]<<(j*8);"
    assert violations(generated.replace(copies, loop), "storage-byte-loop-mutant")
    print("PASS fixed-width GCC -O2 loads/stores; byte-loop codegen mutant killed")


PROGRAM = """fn inc16 a view ushort 1024 b edit ushort 1024 to void
for i ulong 1024
put b i add get a i 1
end
ret
end
fn inc32 a view uint 1024 b edit uint 1024 to void
for i ulong 1024
put b i add get a i 1
end
ret
end
fn copy32 a view f32 1024 b edit f32 1024 to void
for i ulong 1024
put b i get a i
end
ret
end
fn word out edit uchar 20480 off ulong value uint to void
for j ulong 4
shift = uint mul j 8
part = and shr value shift 255
put out add off j uchar part
end
ret
end
fn readword input view uchar 4096 off ulong to uint
x = uint 0
for j ulong 4
p = add off j
v = uint get input p
shift = uint mul j 8
x = or x shl v shift
end
ret x
end
fn process16 input view uchar 4096 output edit uchar 20480 to void
a = new ushort 1024 0
b = new ushort 1024 0
for i ulong 1024
x = readword view input mul i 4
put a i ushort and x 65535
end
inc16 view a b
for i ulong 1024
word output mul i 20 uint get b i
end
ret
end
fn process32 input view uchar 4096 output edit uchar 20480 to void
a = new uint 1024 0
b = new uint 1024 0
for i ulong 1024
put a i readword view input mul i 4
end
inc32 view a b
for i ulong 1024
word output add mul i 20 4 get b i
end
ret
end
fn processf input view uchar 4096 output edit uchar 20480 to void
a = new f32 1024 0.0f32
b = new f32 1024 0.0f32
for i ulong 1024
put a i bitcast f32 readword view input mul i 4
end
copy32 view a b
for i ulong 1024
off = mul i 20
word output add off 8 bitcast uint get b i
word output add off 12 bitcast uint add get b i 1.0f32
word output add off 16 bitcast uint fsqrt get b i
end
ret
end
fn main to int
input = new uchar 4096 0
output = new uchar 20480 0
more = true
while more
have = ulong 0
while lt have 4096
n = read 0 input have sub 4096 have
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
process16 view input output
process32 view input output
processf view input output
sent = ulong 0
while lt sent 20480
n = write 1 output sent sub 20480 sent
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
    with tempfile.TemporaryDirectory(prefix="omega-seeded-views-") as td:
        w = Path(td)
        # Exhaustive u16 followed by exactly 2^20 deterministic random u32 bit patterns.
        # The same words are bitcast to f32, not converted through a host float.
        edges = [0, 0x80000000, 1, 0x80000001, 0x007fffff, 0x00800000,
                 0x7f7fffff, 0xff7fffff, 0x7f800000, 0xff800000,
                 0x7f800001, 0x7fc12345, 0xff800001, 0xffc12345, 0xffffffff]
        rng = random.Random(0xE5B32567)
        words = list(range(65536)) + edges + [rng.getrandbits(32) for _ in range(1048576)]
        words.extend([0] * (-len(words) % 1024))
        data = b"".join(x.to_bytes(4, "little") for x in words)
        binary = w / "oracle"
        binary.write_bytes(run([OMC], PROGRAM.encode()))
        binary.chmod(0o755)
        expected = run([binary], data)
        generated = convert(PROGRAM)
        storage_codegen(generated, w)
        host = w / "host"
        cc(generated, host)
        actual = run([host], data)
        assert actual == expected, "typed arrays/rounding/sqrt differ from pinned omc"
        print("PASS exhaustive-u16=65536 random-u32-f32=1048576 edge-bits=15")
        x86 = w / "x86"
        cc(generated, x86, compiler="x86_64-linux-gnu-gcc")
        assert run([os.environ.get("QEMU_X86_64", "qemu-x86_64"), "-L", "/usr/x86_64-linux-gnu", x86], data) == expected
        print("PASS x86 emulated C identical on complete typed-view and fsqrt stream")
        # Corrupt each new feature independently. Every comparison must detect it.
        mutations = {
            "ushort-load": (b"__builtin_memcpy(&x,b,2);v=x;", b"__builtin_memcpy(&x,b,2);v=x^(t==3);"),
            "uint-store": (b"uint32_t x=(uint32_t)v;__builtin_memcpy(b,&x,4);", b"uint32_t x=(uint32_t)(v^(t==4));__builtin_memcpy(b,&x,4);"),
            "f32-store": (b"uint32_t x=(uint32_t)v;__builtin_memcpy(b,&x,4);", b"uint32_t x=(uint32_t)(v&(t==11?~UINT64_C(1):UINT64_MAX));__builtin_memcpy(b,&x,4);"),
            "fsqrt": (b"case 20:z=o_sqrt32(x);break;", b"case 20:z=x;break;"),
        }
        for name, (old, new) in mutations.items():
            assert generated.count(old) == 1, (name, "mutation site")
            exe = w / name
            cc(generated.replace(old, new), exe)
            assert run([exe], data) != expected, (name, "survived")
            print("PASS killed", name)
        # Compile-time out-of-range index is error 21 for every new view type.
        for typ in ("ushort", "uint", "f32"):
            src = f"fn bad a view {typ} 2 to {typ}\nret get a 2\nend\n"
            path = w / ("refuse-" + typ + ".om")
            path.write_text(src)
            p = subprocess.run([ROOT / "tools/bridge-seeded", "c", path], capture_output=True)
            assert p.returncode and not p.stdout and b"error 21" in p.stderr, (typ, p.stderr)
            print("PASS refused out-of-range", typ)
        # Seeded function-only units cannot access the global pool (error 9).
        # Exercise global storage in a program instead of bypassing that gate.
        for typ, literal, cast in (("ushort", "65535", "ulong"), ("uint", "4294967295", "ulong"), ("f32", "-0.0f32", "ulong bitcast uint")):
            src = f"""global bank {typ} 2
fn main to int
put bank 0 {literal}
put bank 1 get bank 0
bits = {cast} get bank 1
out = new uchar 8 0
for j ulong 8
shift = mul j 8
put out j uchar and shr bits shift 255
end
n = write 1 out 0 8
ret 0
end
"""
            oracle = w / ("global-" + typ)
            oracle.write_bytes(run([OMC], src.encode()))
            oracle.chmod(0o755)
            host = w / ("global-host-" + typ)
            cc(convert(src), host)
            assert run([host]) == run([oracle]), typ
            print("PASS standalone global array", typ)
        # All public view checks include true element width, exact count and result overlap.
        for typ, ct, literal in (("ushort", C.c_uint16, "0"), ("uint", C.c_uint32, "0"), ("f32", C.c_uint32, "0.0f32")):
            src = f"fn probe a view {typ} 2 b edit {typ} 2 i ulong to {typ}\nput b 0 get a i\nret get a i\nend\n"
            libpath = w / (typ + ".so")
            cc(convert(src), libpath, True)
            lib = C.CDLL(str(libpath))
            fn = lib.omega_probe
            fn.restype = C.c_uint32
            fn.argtypes = [C.c_void_p, C.c_void_p, C.c_uint64, C.c_void_p, C.c_uint64, C.c_uint64]
            a, b = (ct * 2)(), (ct * 2)()
            result = C.c_uint64(0x0123456789abcdef)
            assert fn(C.byref(result), a, 2, b, 2, 2) == 3
            assert result.value == 0x0123456789abcdef
            assert fn(C.byref(result), a, 1, b, 2, 0) == 32
            assert fn(C.byref(result), None, 2, b, 2, 0) == 32
            assert fn(C.byref(result), a, 2, a, 2, 0) == 32
            assert fn(C.cast(C.byref(a, C.sizeof(ct)), C.c_void_p), a, 2, b, 2, 0) == 32
            assert fn(C.byref(result), a, 2, C.byref(b, 1), 2, 0) == 32
            assert fn(C.byref(result, 1), a, 2, b, 2, 0) == 32
            assert fn(C.byref(result), C.c_void_p(-C.sizeof(ct)), 2, b, 2, 0) == 32
            assert fn(C.byref(result), a, 2, b, 2, 0) == 0
            print("PASS runtime bounds/count/null/alias/overlap/recovery", typ)
        for typ, ct, bits in (("f32", C.c_uint32, edges), ("f64", C.c_uint64, [0, 0x8000000000000000, 1, 0x7ff0000000000000, 0x7ff8000000012345])):
            src = f"fn identity x {typ} to {typ}\nret x\nend\n"
            so = w / (typ + "scalar.so")
            ctype = C.c_float if typ == "f32" else C.c_double
            cc(convert(src), so, True)
            fn = C.CDLL(str(so)).omega_identity
            fn.argtypes = [C.POINTER(ctype), ctype]
            fn.restype = C.c_uint32
            for value in bits:
                arg = ctype.from_buffer_copy(ct(value))
                out = ctype()
                assert fn(C.byref(out), arg) == 0
                assert ct.from_buffer_copy(out).value == value
            # Mutant changes result-width marshalling; typed result bit oracle kills it.
            code = convert(src)
            old = b"o_put(result,1,0,_result," + (b"11" if typ == "f32" else b"12") + b")"
            assert code.count(old) == 1
            bad = code.replace(old, old.replace(b"_result", b"(_result^1)"))
            cc(bad, so.with_name(typ + "mutant.so"), True)
            mf = C.CDLL(str(so.with_name(typ + "mutant.so"))).omega_identity
            mf.argtypes, mf.restype = fn.argtypes, fn.restype
            out = ctype()
            assert mf(C.byref(out), ctype()) == 0 and ct.from_buffer_copy(out).value != 0
            print("PASS typed scalar and killed ABI mutant", typ)
    print("SEEDED-VIEWS PASS")


if __name__ == "__main__":
    main()
