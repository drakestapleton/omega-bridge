#!/usr/bin/env python3
"""Freestanding borrowed-byte pathlen differential (A64 host and x86 QEMU).

The reference is the hosted pathlen scan: a bounded memchr, never past n.
WolframLanguageEvaluator: Sum[n + 1, {n, 0, 256}] + 2 -> 33155
plus three guard-page lengths (1, 16, 256) = 33158 checks.

Empty NULL is status 0 and result 0. Nonempty NULL is status 32 and the
result slot is left unchanged. A guard page immediately after the bound must
not be read.

Six source mutants and one generated-binding mutant must each die on both
targets. A crash counts as a kill. This is host and emulated evidence, not
chip qualification.
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UNIT = ROOT / "tests/native/freestanding/pathlen.om"
OMC = os.environ.get(
    "OMEGA_NATIVE_OMC",
    "/tmp/sweep/L1/wt/978/build/T624/seed/seed/out/omc",
)
OMC2 = os.environ.get(
    "OMEGA_NATIVE_OMC2",
    str(Path.home() / "work/cudastack/omega-mv/seed/out/omc"),
)
X86_OMC = os.environ.get(
    "OMEGA_NATIVE_X86_OMC",
    "/tmp/sweep/L1/wt/924/seed/out/omc",
)
QEMU = os.environ.get(
    "QEMU_X86_64",
    str(Path.home() / ".local/opt/qemu-oracle-10.0.14/build/qemu-x86_64"),
)
CHECKS = 33158

HARNESS = r"""
#include "omega_native.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <unistd.h>
static int want_of(const uint8_t *p, uint64_t n, uint64_t *out) {
  if (n == 0) { *out = 0; return 0; }
  if (!p) return 32;
  const void *z = memchr(p, 0, (size_t)n);
  *out = z ? (uint64_t)((const uint8_t *)z - p) : n;
  return 0;
}
static int check(const uint8_t *p, uint64_t n) {
  uint64_t got = 0xA5A5A5A5ULL, want = 0;
  int ws = want_of(p, n, &want);
  uint32_t st = omega2_pathlen(&got, p, n);
  if (st != (uint32_t)ws) return 1;
  if (st == 0 && got != want) return 2;
  if (st != 0 && got != 0xA5A5A5A5ULL) return 3;
  return 0;
}
int main(void) {
  unsigned checks = 0;
  if (check(NULL, 0)) return 10;
  checks++;
  if (check(NULL, 1)) return 11;
  checks++;
  unsigned char data[257];
  for (uint64_t n = 0; n <= 256; ++n) {
    for (uint64_t split = 0; split <= n; ++split) {
      memset(data, 'x', sizeof data);
      data[split] = 0;
      if (check(data, n)) return 12;
      checks++;
    }
  }
  long ps = sysconf(_SC_PAGESIZE);
  if (ps < 256) return 13;
  void *map = mmap(NULL, (size_t)ps * 2, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANONYMOUS, -1, 0);
  if (map == MAP_FAILED) return 14;
  if (mprotect((char *)map + ps, (size_t)ps, PROT_NONE) != 0) return 15;
  const uint64_t guards[] = {1, 16, 256};
  for (unsigned g = 0; g < 3; ++g) {
    uint64_t n = guards[g];
    unsigned char *p = (unsigned char *)map + ps - (long)n;
    memset(p, 0x41, (size_t)n);
    if (check(p, n)) return 16;
    checks++;
  }
  if (checks != 33158u) return 17;
  printf("PASS pathlen freestanding differential checks=%u\n", checks);
  return 0;
}
"""

# Each source mutant is one unique site in pathlen.om. The binding mutant drops
# the generated nonempty-NULL refusal so the unit is entered on NULL.
SOURCE_MUTANTS = (
    ("off-by-one", "ret i\n", "ret add i 1\n"),
    ("wrong-terminator", "if eq b 0\n", "if eq b 1\n"),
    ("short-loop", "for i ulong n\n", "for i ulong sub n ulong 1\n"),
    ("ignore-absent", "ret n\n", "ret ulong 0\n"),
    ("past-index", "b = get a i\n", "b = get a add i 1\n"),
    ("past-bound", "for i ulong n\n", "for i ulong add n ulong 1\n"),
)
BIND_OLD = "if (ombr2_view(sp, &ns, o_a, o_a_len, 1u, 0))"
BIND_NEW = "if (0 && ombr2_view(sp, &ns, o_a, o_a_len, 1u, 0))"


def run(cmd, env=None, timeout=120):
    return subprocess.run(
        cmd,
        env=env,
        timeout=timeout,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )


def fail(msg):
    print("FAIL " + msg, flush=True)
    sys.exit(1)


def build(out, unit, target, cc):
    env = dict(os.environ)
    env["OMEGA_NATIVE_OMC"] = OMC
    env["OMEGA_NATIVE_OMC2"] = OMC2
    env["CC"] = cc
    cmd = [str(ROOT / "tools/native"), "--freestanding"]
    if target == "x86linux":
        env["OMEGA_NATIVE_X86_OMC"] = X86_OMC
        cmd += ["--target", "x86linux"]
    cmd += [str(out), str(unit)]
    r = run(cmd, env)
    if r.returncode != 0:
        sys.stdout.buffer.write(r.stdout)
        fail("tools/native %s rc %s" % (target, r.returncode))


def link(out, cc, extra):
    src = out / "harness.c"
    src.write_text(HARNESS)
    cmd = [cc, "-O2", "-Wall", "-Wextra", "-Werror", "-I", str(out),
           "-o", str(out / "harness"), str(src), str(out / "omega_native.o")] + extra
    r = run(cmd)
    if r.returncode != 0:
        sys.stdout.buffer.write(r.stdout)
        fail("link rc %s" % r.returncode)


def execute(out, target):
    exe = out / "harness"
    if target == "aarch64linux":
        cmd = [str(exe)]
    else:
        cmd = [QEMU, str(exe)]
    return run(cmd, timeout=60)


def expect_pass(out, target, label):
    r = execute(out, target)
    text = r.stdout.decode("utf-8", "replace")
    if r.returncode != 0 or "PASS pathlen freestanding differential checks=%u" % CHECKS not in text:
        sys.stdout.buffer.write(r.stdout)
        fail("%s %s positive rc %s" % (target, label, r.returncode))
    print("PASS %s %s" % (target, label), flush=True)


def expect_kill(out, target, name):
    r = execute(out, target)
    text = r.stdout.decode("utf-8", "replace")
    if r.returncode == 0 and "PASS pathlen" in text:
        fail("%s mutant %s not killed" % (target, name))
    print("PASS %s mutant %s killed rc %s" % (target, name, r.returncode), flush=True)


def recompile_object(out, cc):
    cmd = [cc, "-std=gnu11", "-O2", "-Wall", "-Wextra", "-Werror", "-Wmissing-prototypes",
           "-ffreestanding", "-fno-builtin", "-fno-stack-protector",
           "-include", str(out / "omega_native.h"),
           "-c", "-o", str(out / "omega_native.o"), str(out / "omega_native.c")]
    r = run(cmd)
    if r.returncode != 0:
        sys.stdout.buffer.write(r.stdout)
        fail("recompile rc %s" % r.returncode)


def one_target(target, cc, link_extra, work):
    out = work / target
    out.mkdir()
    build(out, UNIT, target, cc)
    link(out, cc, link_extra)
    expect_pass(out, target, "differential")
    src = UNIT.read_text()
    for name, old, new in SOURCE_MUTANTS:
        if src.count(old) != 1:
            fail("mutant %s site found %s times" % (name, src.count(old)))
        mut = work / (name + ".om")
        mut.write_text(src.replace(old, new, 1))
        mout = work / (target + "-" + name)
        mout.mkdir()
        build(mout, mut, target, cc)
        link(mout, cc, link_extra)
        expect_kill(mout, target, name)
    native = (out / "omega_native.c").read_text()
    if native.count(BIND_OLD) != 1:
        fail("binding site found %s times" % native.count(BIND_OLD))
    (out / "omega_native.c").write_text(native.replace(BIND_OLD, BIND_NEW, 1))
    recompile_object(out, cc)
    link(out, cc, link_extra)
    expect_kill(out, target, "nonempty-null")


def main():
    for p in (OMC, OMC2, X86_OMC, QEMU, UNIT):
        if not Path(p).is_file():
            fail("missing " + p)
    work = Path(tempfile.mkdtemp(prefix="pathlen-diff-"))
    try:
        one_target("aarch64linux", "cc", [], work)
        one_target("x86linux", "x86_64-linux-gnu-gcc", ["-static"], work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("PASS freestanding pathlen differential A64+x86 mutants=7 checks=%u" % CHECKS)


if __name__ == "__main__":
    main()
