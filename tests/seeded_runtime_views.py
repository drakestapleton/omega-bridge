#!/usr/bin/env python3
"""Bounded/unsized runtime views: independent C reference, host and emulated x86.

WolframLanguageEvaluator: {2^64-1,Table[{z,Quotient[2^64-1,z],
Quotient[2^64-1,z]+1},{z,{1,2,4,8}}]} -> {18446744073709551615,
{{1,18446744073709551615,18446744073709551616},
{2,9223372036854775807,9223372036854775808},
{4,4611686018427387903,4611686018427387904},
{8,2305843009213693951,2305843009213693952}}}.
The reference uses unsigned division before multiplication, then half-open ranges.
No test dereferences a synthetic pointer. Both sides use real storage for accesses.
"""
import os
from pathlib import Path
import subprocess
import tempfile

from seeded_views import run, cc, storage_codegen

ROOT = Path(__file__).resolve().parents[1]


def convert(source, work, runtime=True, mode="c"):
    path = work / "source.om"
    path.write_text(source)
    return run([ROOT / "tools/bridge-seeded", *(["--runtime-views"] if runtime else []), mode, path])


def unit(typ, unsized):
    shape = "*" if unsized else "256"
    return ("om2\n" if unsized else "") + f"""fn extent a view {typ} {shape} to ulong
ret len a
end
fn probe a view {typ} {shape} b edit {typ} {shape} i ulong to ulong
if eq i 18446744073709551615
ret extent view a
end
if eq i 0
put b 0 get a 0
else
put b i get a i
end
ret len b
end
"""


RUNNER = r"""
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "unit.h"
#define CHECK(x) do { if(!(x)){fprintf(stderr,"line %d: %s\n",__LINE__,#x);return 1;} }while(0)
static int valid(const void*p,uint64_t n){
 uintptr_t a=(uintptr_t)p;
 if(n>UINTPTR_MAX/WIDTH)return 0;
 if(CAP && n>CAP)return 0;
 if(!n)return 1;
 return p && a%WIDTH==0 && a<=UINTPTR_MAX-n*WIDTH;
}
static int overlap(const void*a,uint64_t an,const void*b,uint64_t bn){
 if(!an||!bn)return 0;
 uintptr_t x=(uintptr_t)a,y=(uintptr_t)b;
 return x<y+bn*WIDTH && y<x+an*WIDTH;
}
static unsigned reference(uint64_t*r,const void*a,uint64_t an,void*b,uint64_t bn,uint64_t i){
 if(!valid(a,an)||!valid(b,bn)||overlap(a,an,b,bn))return 32;
 if(i==UINT64_MAX){*r=an;return 0;}
 if(i>=an||i>=bn)return 3;
 memcpy((unsigned char*)b+i*WIDTH,(const unsigned char*)a+i*WIDTH,WIDTH);
 *r=bn;return 0;
}
int main(void){
 _Alignas(8) unsigned char bank[8192],expect[8192];
 uint64_t actual=77,want=77;
 memset(bank,0xa5,sizeof bank);memset(expect,0xa5,sizeof expect);
 memset(bank+4096,0x5a,4096);memset(expect+4096,0x5a,4096);
 uint64_t counts[]={0,1,2,255,256,257,UINT64_MAX,UINT64_MAX/WIDTH,UINT64_MAX/WIDTH+ (WIDTH!=1)};
 for(unsigned j=0;j<sizeof(counts)/sizeof(counts[0]);++j){
  uint64_t n=counts[j];
  unsigned s=reference(&want,expect,n,expect+4096,n,UINT64_MAX);
  unsigned t=omega_probe(&actual,bank,n,bank+4096,n,UINT64_MAX);
  CHECK(s==t);if(!s)CHECK(want==actual);
 }
 for(uint64_t n=0;n<=256;++n){
  uint64_t indices[]={0,n,n?n-1:0,UINT64_MAX};
  for(unsigned j=0;j<4;++j){
   actual=want=77;
   unsigned s=reference(&want,expect,n,expect+4096,n,indices[j]);
   unsigned t=omega_probe(&actual,bank,n,bank+4096,n,indices[j]);
   CHECK(s==t);CHECK(want==actual);CHECK(!memcmp(bank,expect,sizeof bank));
  }
 }
 /* Empty views are no ranges, including NULL and an interior misaligned pointer. */
 CHECK(omega_probe(&actual,NULL,0,NULL,0,UINT64_MAX)==0&&actual==0);
 CHECK(omega_probe(&actual,bank+1,0,bank,1,UINT64_MAX)==0);
 CHECK(omega_probe(&actual,bank,1,bank+1,0,UINT64_MAX)==0);
 CHECK(omega_probe(&actual,NULL,1,bank,1,UINT64_MAX)==32);
 CHECK(omega_probe(&actual,bank,1,NULL,1,UINT64_MAX)==32);
 if(WIDTH>1)CHECK(omega_probe(&actual,bank+1,1,bank+4096,1,UINT64_MAX)==32);
 CHECK(omega_probe(&actual,bank,1,bank,1,UINT64_MAX)==32);
 CHECK(omega_probe(&actual,bank,2,bank+WIDTH,1,UINT64_MAX)==32);
 CHECK(omega_probe(&actual,bank,1,bank+WIDTH,1,UINT64_MAX)==0);
 /* Distinguish read bounds from write bounds: the other access remains valid. */
 CHECK(omega_probe(&actual,bank,1,bank+4096,2,1)==3);
 CHECK(omega_probe(&actual,bank,2,bank+4096,1,1)==3);
 CHECK(omega_probe((uint64_t*)bank,bank,1,bank+4096,1,UINT64_MAX)==32);
 CHECK(omega_probe(NULL,bank,0,bank,0,UINT64_MAX)==32);
 CHECK(omega_probe(&actual,(void*)(UINTPTR_MAX-(WIDTH-1)),1,bank,0,UINT64_MAX)==32);
 if(!CAP){
  /* Maximum nonwrapping range disjoint from live result storage; no access. */
  uintptr_t base=(uintptr_t)&actual+sizeof actual;
  uint64_t n=(UINTPTR_MAX-base)/WIDTH;
  CHECK(omega_probe(&actual,(void*)base,n,NULL,0,UINT64_MAX)==0&&actual==n);
  CHECK(omega_probe(&actual,(void*)base,n+1,NULL,0,UINT64_MAX)==32);
  if(WIDTH>1)CHECK(omega_probe(&actual,(void*)(uintptr_t)WIDTH,UINT64_MAX/WIDTH+1,NULL,0,UINT64_MAX)==32);
 }
 puts("RUNTIME-VIEW REFERENCE PASS");return 0;
}
"""


def execute(code, header, work, typ, cap, name, compiler="cc", runner=(), success=True):
    (work / "unit.h").write_bytes(header)
    source = work / (name + ".c")
    generated = work / (name + "-unit.c")
    source.write_text(f"#define WIDTH {dict(uchar=1,ushort=2,uint=4,ulong=8,f32=4)[typ]}\n#define CAP {cap}\n" + RUNNER)
    generated.write_bytes(code)
    binary = work / name
    run([compiler, "-std=gnu11", "-O2", "-ffp-contract=off", "-Wall", "-Wextra", "-Werror", "-DOMEGA_LIBRARY", generated, source, "-o", binary])
    p = subprocess.run([*runner, str(binary)], capture_output=True, timeout=300)
    if success:
        assert p.returncode == 0, (name,p.returncode,p.stderr.decode())
        assert p.stdout.endswith(b"RUNTIME-VIEW REFERENCE PASS\n")
    else:
        assert p.returncode != 0, (name,"mutant survived")
    return p


def main():
    with tempfile.TemporaryDirectory(prefix="omega-runtime-views-") as td:
        w=Path(td)
        for typ in ("uchar","ushort","uint","ulong","f32"):
            for unsized in (False,True):
                source=unit(typ,unsized)
                code=convert(source,w)
                header=convert(source,w,mode="h")
                cap=0 if unsized else 256
                name=typ+("-unsized" if unsized else "-bounded")
                execute(code,header,w,typ,cap,name)
                execute(code,header,w,typ,cap,name+"-x86","x86_64-linux-gnu-gcc",[os.environ.get("QEMU_X86_64","qemu-x86_64"),"-L","/usr/x86_64-linux-gnu"])
                print("PASS host/reference and x86 EMULATED",name)
                if typ=="uint" and unsized:
                    mutants={
                      "bounds-get":(b"if(i>=n)o_trap(3);unsigned w=",b"if(0)o_trap(3);unsigned w=",1),
                      "bounds-put":(b"if(i>=n)o_trap(3);unsigned w=",b"if(0)o_trap(3);unsigned w=",2),
                      "declared-overlap":(b"p1_n*4",b"256*4",None),
                      "null":(b"if(!p)return 0;",b"if(0)return 0;",None),
                      "overflow":(b"if(n>UINTPTR_MAX/z)return 0;",b"if(0)return 0;",None),
                    }
                    for m,(old,new,occurrence) in mutants.items():
                        assert old in code,m
                        if occurrence:
                            pieces=code.split(old)
                            assert len(pieces)==3
                            mutated=old.join(pieces[:occurrence])+new+old.join(pieces[occurrence:])
                        else:
                            mutated=code.replace(old,new)
                        execute(mutated,header,w,typ,cap,"mutant-"+m,success=False)
                        print("PASS killed",m)
                    storage_codegen(code,w)
        # Fixed profile still requires exactly the declared shape.
        source=unit("uint",False)
        code=convert(source,w,runtime=False)
        assert b"o_rbuf(" not in code
        so=w/"fixed.so";cc(code,so,True)
        import ctypes as C
        fn=C.CDLL(str(so)).omega_probe
        fn.argtypes=[C.c_void_p,C.c_void_p,C.c_uint64,C.c_void_p,C.c_uint64,C.c_uint64]
        fn.restype=C.c_uint32
        a=(C.c_uint32*256)();b=(C.c_uint32*256)();result=C.c_uint64()
        assert fn(C.byref(result),a,1,b,1,C.c_uint64(-1).value)==32
        assert fn(C.byref(result),a,256,b,256,C.c_uint64(-1).value)==0
        # Readonly/readonly aliases remain admitted, with helper count forwarding.
        ro="om2\nfn extent a view uint * to ulong\nret len a\nend\nfn same a view uint * b view uint * to ulong\nret extent view b\nend\n"
        rocode=convert(ro,w);cc(rocode,w/"ro.so",True)
        rf=C.CDLL(str(w/"ro.so")).omega_same
        rf.argtypes=[C.c_void_p,C.c_void_p,C.c_uint64,C.c_void_p,C.c_uint64];rf.restype=C.c_uint32
        assert rf(C.byref(result),a,1,a,2)==0 and result.value==2
        many = "fn many a view uint 256 b edit uint 256 c edit uint 256 d edit uint 256 e view uint 256 to ulong\nput b 0 get a 0\nput c 0 get e 0\nput d 0 19\nret len a\nend\n"
        manycode=convert(many,w);cc(manycode,w/"many.so",True)
        mf=C.CDLL(str(w/"many.so")).omega_many
        mf.argtypes=[C.c_void_p]+[C.c_void_p,C.c_uint64]*5;mf.restype=C.c_uint32
        c=(C.c_uint32*1)();d=(C.c_uint32*1)()
        a[0]=27
        assert mf(C.byref(result),a,1,b,1,c,1,d,1,a,1)==0
        assert result.value==1 and b[0]==27 and c[0]==27 and d[0]==19
        negatives = [
            "om2 diag\nfn bad a view uint * to ulong\nret len a\nend\n",
            "om2 fmt\nfn bad a view uint * to ulong\nret len a\nend\n",
            "om2\nfn fixed a view uint 2 to ulong\nret len a\nend\nfn bad a view uint * to ulong\nret fixed view a\nend\n",
            "om2\nfn mutate a edit uint * to ulong\nret len a\nend\nfn bad a view uint * to ulong\nret mutate a\nend\n",
            "om2\nfn bad a view uint * b view uint * c view uint * d ulong to ulong\nret d\nend\n",
        ]
        for source in negatives:
            path=w/"unsupported.om";path.write_text(source)
            for mode in ("c","h"):
                p=subprocess.run([ROOT/"tools/bridge-seeded","--runtime-views",mode,path],capture_output=True)
                assert p.returncode and not p.stdout,(source,mode,p.returncode)
        for source in ("fn bad a view uint 2 to uint\nret get a 2\nend\n", "fn bad a view uint * to ulong\nret len a\nend\n", "om2\nfn bad a view uint * to ulong\nret rotr len a 1\nend\n"):
            path=w/"refusal.om";path.write_text(source)
            for mode in ("c","h"):
                p=subprocess.run([ROOT/"tools/bridge-seeded","--runtime-views",mode,path],capture_output=True)
                assert p.returncode and not p.stdout,(source,mode,p.returncode)
        pathsrc = "om2\nfn pathlen a view uchar * to ulong\nfor i ulong len a\nif eq get a i 0\nret i\nend\nend\nret len a\nend\n"
        pathcode=convert(pathsrc,w);pathheader=convert(pathsrc,w,mode="h")
        (w/"path.c").write_bytes(pathcode);(w/"path.h").write_bytes(pathheader)
        (w/"path-ref.c").write_text(r'''
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "path.h"
int main(void){
 unsigned char data[257];uint64_t got=99;
 if(omega_pathlen(&got,NULL,0)||got!=0)return 1;
 if(omega_pathlen(&got,NULL,1)!=32)return 2;
 for(uint64_t n=0;n<=256;++n){
  for(uint64_t split=0;split<=n;++split){
   memset(data,'x',sizeof data);data[split]=0;
   const unsigned char *p=memchr(data,0,n);
   uint64_t want=p?(uint64_t)(p-data):n;
   if(omega_pathlen(&got,data,n)||got!=want)return 3;
  }
 }
 puts("PASS bounded NUL scan reference, including absent/outside-bound terminators");
 return 0;
}
''')
        for compiler,runner,label in [
            ("cc",[],"host"),
            ("x86_64-linux-gnu-gcc",[os.environ.get("QEMU_X86_64","qemu-x86_64"),"-L","/usr/x86_64-linux-gnu"],"x86"),
        ]:
            binary=w/("path-"+label)
            run([compiler,"-std=gnu11","-O2","-Wall","-Wextra","-Werror","-DOMEGA_LIBRARY",w/"path.c",w/"path-ref.c","-o",binary])
            print(run([*runner,binary]).decode().strip(),label)
        print("PASS fixed-count compatibility, readonly aliases, pinned syntax and unsupported-subset refusals")
    print("SEEDED-RUNTIME-VIEWS PASS")


if __name__=="__main__":
    main()
