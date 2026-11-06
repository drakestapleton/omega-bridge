#!/usr/bin/env python3
"""Exercise the same f32/f64 native units from C, ctypes, Rust, Zig and Go.

No host floating arithmetic supplies an expected answer: each input/result is
compared as its original unsigned bit pattern, including NaN payloads and -0.
"""
import ctypes as C
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def run(cmd, env=None, cwd=None):
    p = subprocess.run([str(x) for x in cmd], capture_output=True, env=env, cwd=cwd, timeout=300)
    assert p.returncode == 0, (cmd, p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace"))
    return p.stdout


C_TEST = r'''#include <stdint.h>
#include <string.h>
#include "omega_native.h"
int main(void){
  uint32_t b32[]={0,0x80000000u,1,0x007fffffu,0x7f800000u,0xff800000u,0x7fc12345u,0x7f800001u};
  uint64_t b64[]={0,UINT64_C(0x8000000000000000),1,UINT64_C(0xfffffffffffff),UINT64_C(0x7ff0000000000000),UINT64_C(0xfff0000000000000),UINT64_C(0x7ff8000000012345),UINT64_C(0x7ff0000000000001)};
  for(unsigned i=0;i<8;i++){
    float x32,y32;double x64,y64;uint32_t r32;uint64_t r64;
    memcpy(&x32,&b32[i],4);memcpy(&x64,&b64[i],8);
    if(omega_identity32(&y32,x32)||omega_identity64(&y64,x64))return 1;
    memcpy(&r32,&y32,4);memcpy(&r64,&y64,8);
    if(r32!=b32[i]||r64!=b64[i])return 2;
    float source,dest=0.0f;uint32_t stored;
    memcpy(&source,&b32[7-i],4);
    if(omega_array32(&y32,x32,&source,1,&dest,1))return 4;
    memcpy(&r32,&y32,4);memcpy(&stored,&dest,4);
    if(r32!=b32[7-i]||stored!=b32[i])return 5;
    if(omega_array32(&y32,x32,&source,0,&dest,1)!=OMEGA_BAD_ARG)return 6;
    if(omega_array32(&source,x32,&source,1,&dest,1)!=OMEGA_BAD_ARG)return 7;
    if(omega_array32(&y32,x32,&source,1,&source,1)!=OMEGA_BAD_ARG)return 8;
    memcpy(&r32,&y32,4);memcpy(&stored,&dest,4);
    if(r32!=b32[7-i]||stored!=b32[i])return 9;
  }
  if(omega_identity32(0,0.0f)!=OMEGA_BAD_ARG||omega_identity64(0,0.0)!=OMEGA_BAD_ARG)return 3;
  return 0;
}
'''
RUST_TEST = r'''mod omega_native;
use omega_native::*;
fn main(){unsafe {
 for b in [0u32,0x80000000,1,0x007fffff,0x7f800000,0xff800000,0x7fc12345,0x7f800001]{
  let mut r=0f32;assert_eq!(omega_identity32(&mut r,f32::from_bits(b)),0);assert_eq!(r.to_bits(),b);
 }
 for b in [0u64,0x8000000000000000,1,0xfffffffffffff,0x7ff0000000000000,0xfff0000000000000,0x7ff8000000012345,0x7ff0000000000001]{
  let mut r=0f64;assert_eq!(omega_identity64(&mut r,f64::from_bits(b)),0);assert_eq!(r.to_bits(),b);
 }
}}
'''
ZIG_TEST = r'''const n=@import("omega_native.zig");
pub fn main() void {
 for([_]u32{0,0x80000000,1,0x007fffff,0x7f800000,0xff800000,0x7fc12345,0x7f800001}) |b| {
  var r:f32=0;if(n.omega_identity32(&r,@as(f32,@bitCast(b)))!=0) @panic("status32");
  if(@as(u32,@bitCast(r))!=b) @panic("bits32");
 }
 for([_]u64{0,0x8000000000000000,1,0xfffffffffffff,0x7ff0000000000000,0xfff0000000000000,0x7ff8000000012345,0x7ff0000000000001}) |b| {
  var r:f64=0;if(n.omega_identity64(&r,@as(f64,@bitCast(b)))!=0) @panic("status64");
  if(@as(u64,@bitCast(r))!=b) @panic("bits64");
 }
}
'''
GO_TEST = r'''package omeganative
import("math";"testing")
func TestFloatBits(t *testing.T){
 for _,b:=range []uint32{0,0x80000000,1,0x007fffff,0x7f800000,0xff800000,0x7fc12345,0x7f800001}{
  var r float32;if Omega_identity32(&r,math.Float32frombits(b))!=0||math.Float32bits(r)!=b{t.Fatal("f32",b)}
 }
 for _,b:=range []uint64{0,0x8000000000000000,1,0xfffffffffffff,0x7ff0000000000000,0xfff0000000000000,0x7ff8000000012345,0x7ff0000000000001}{
  var r float64;if Omega_identity64(&r,math.Float64frombits(b))!=0||math.Float64bits(r)!=b{t.Fatal("f64",b)}
 }
}
'''


def main():
    profile = os.environ.get("OMEGA_NATIVE_FLOAT_PROFILE", "e5")
    assert profile in ("e5", "next"), profile
    option = "--float-next" if profile == "next" else "--float"
    with tempfile.TemporaryDirectory(prefix="omega-native-float-") as td:
        w = Path(td)
        units = []
        for width in (32, 64):
            p = w / f"identity{width}.om"
            p.write_text(f"fn identity{width} x f{width} to f{width}\nret x\nend\n")
            units.append(p)
        array_unit = w / "array32.om"
        array_unit.write_text("fn array32 x f32 a view f32 1 b edit f32 1 to f32\nput b 0 x\nret get a 0\nend\n")
        units.append(array_unit)
        out = w / "out"
        for bad in (["--freestanding"], ["--target", "x86linux"]):
            refused = w / ("refused-" + bad[-1].replace("--", ""))
            p = subprocess.run([ROOT / "tools/native", option, *bad, refused, *units], capture_output=True)
            assert p.returncode == 110 and not refused.exists(), (bad, p.returncode, p.stderr)
        print("PASS native float unsupported target/freestanding refused before output")
        print(run([ROOT / "tools/native", option, out, *units]).decode().strip())
        framed = (out / "work/units.in").read_bytes()
        for mode in ("c", "h", "python", "rust", "zig", "go"):
            p = subprocess.run([out / "work/native-gen", mode], input=framed, capture_output=True)
            assert p.returncode == 110 and not p.stdout, (mode, p.returncode, p.stdout)
        print("PASS direct framed-generator float signatures require explicit profile")
        host_out = w / "host"
        run([ROOT / "tools/native", option, "--host", host_out, *units])
        host_caller = host_out / "float.c"
        host_caller.write_text(C_TEST)
        host_exe = host_out / "float-c"
        run([os.environ.get("CC", "cc"), "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", host_caller, "-L" + str(host_out), "-lomega_native", "-Wl,-rpath," + str(host_out), "-o", host_exe])
        run([host_exe])
        print("PASS native float explicit host-profile C marshalling")
        caller = out / "float.c"
        caller.write_text(C_TEST)
        exe = out / "float-c"
        run([os.environ.get("CC", "cc"), "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", caller, "-L" + str(out), "-lomega_native", "-Wl,-rpath," + str(out), "-o", exe])
        run([exe])
        print("PASS native float C: NaN payloads/-0/denormals/inf/null")
        spec = importlib.util.spec_from_file_location("native_float", out / "omega_native.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for width, ct, ft, values in ((32, C.c_uint32, C.c_float, [0, 0x80000000, 1, 0x007fffff, 0x7f800000, 0xff800000, 0x7fc12345, 0x7f800001]), (64, C.c_uint64, C.c_double, [0, 0x8000000000000000, 1, 0xfffffffffffff, 0x7ff0000000000000, 0xfff0000000000000, 0x7ff8000000012345, 0x7ff0000000000001])):
            fn = getattr(module, f"omega_identity{width}")
            for bits in values:
                arg, result = ft.from_buffer_copy(ct(bits)), ft()
                assert fn(C.byref(result), arg) == 0
                assert ct.from_buffer_copy(result).value == bits
        print("PASS native float Python ctypes: NaN payloads/-0/denormals/inf")
        rust = os.environ.get("RUSTC") or shutil.which("rustc")
        if rust:
            p = out / "float.rs"
            p.write_text(RUST_TEST)
            exe = out / "float-rust"
            run([rust, "--edition=2021", p, "-L", "native=" + str(out), "-C", "link-arg=-Wl,-rpath," + str(out), "-o", exe])
            run([exe])
            print("PASS native float Rust: NaN payloads/-0/denormals/inf")
        else:
            print("NOT_RUN native float Rust: rustc not on PATH and RUSTC unset")
        zig = os.environ.get("ZIG") or shutil.which("zig")
        if zig:
            p = out / "float.zig"
            p.write_text(ZIG_TEST)
            exe = out / "float-zig"
            run([zig, "build-exe", p, "-L" + str(out), "-lomega_native", "-lc", "-rpath", out, "-femit-bin=" + str(exe)])
            run([exe])
            print("PASS native float Zig: NaN payloads/-0/denormals/inf")
        else:
            print("NOT_RUN native float Zig: zig not on PATH and ZIG unset")
        go = os.environ.get("GO") or shutil.which("go")
        if go:
            # cgo directory must contain only generated library C and its Go test.
            caller.unlink()
            (out / "go.mod").write_text("module omeganative\n\ngo 1.23\n")
            (out / "float_test.go").write_text(GO_TEST)
            env = dict(os.environ, CGO_ENABLED="1", CGO_LDFLAGS="-Wl,-rpath," + str(out))
            run([go, "test", "."], env=env, cwd=out)
            print("PASS native float Go: NaN payloads/-0/denormals/inf")
        else:
            print("NOT_RUN native float Go: go not on PATH and GO unset")
        # The native scalar bit-copy mutant must fail the same C oracle.
        cfile = out / "omega_native.c"
        code = cfile.read_text()
        for size in (4, 8):
            old = f"if(!status)memcpy(result,&r,{size})"
            assert code.count(old) == (2 if size == 4 else 1)
            cfile.write_text(code.replace(old, "r^=1;" + old))
            run([os.environ.get("CC", "cc"), "-std=gnu11", "-O2", "-fPIC", "-shared", "-include", out / "omega_native.h", cfile, "-o", out / "libomega_native.so"])
            p = subprocess.run([out / "float-c"], capture_output=True)
            assert p.returncode == 2, ("native float ABI mutant survived", size, p.returncode)
            print("PASS killed native float ABI marshalling mutant, bytes", size)
    print("NATIVE-FLOAT PASS (see per-language NOT_RUN lines)")


if __name__ == "__main__":
    main()
