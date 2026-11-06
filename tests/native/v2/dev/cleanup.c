/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception */
#define _GNU_SOURCE
#include "omega_native.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/mman.h>
#include <unistd.h>
/* The qualification compiler replaces only mbind's cleanup munmap with getpid,
 * a side-effect-free nonzero result. This forces cleanup failure deterministically
 * without changing global VMA limits or interfering with any foreign range.
 * WolframLanguageEvaluator: 2^36 -> 68719476736, address in bytes. */
int main(void)
{
    omega_native_context *c = 0;
    uint64_t h = 0, out = 99;
    assert(omega_native_context_create(2, &c) == OMEGA_OK);
    assert(omega2_ctx_reserve(c, &h, UINT64_C(68719476736), 4096) == OMEGA_OK);
    assert((int64_t)h > 0);
    int fd = memfd_create("quarantine", MFD_CLOEXEC);
    assert(fd >= 0 && ftruncate(fd, 4096) == 0);
    assert(omega2_ctx_attach(c, &out, h, -1) == 3 && out == 99);
    assert(omega_native_context_destroy(c) == OMEGA_CONTEXT_BUSY);
    assert(omega2_ctx_address(c, &out, h) == OMEGA_OK && out == UINT64_C(68719476736));
    out = 99;
    assert(omega2_ctx_attach(c, &out, h, fd) == 3 && out == 99);
    assert(omega2_ctx_fetch(c, &out, h) == 3 && out == 99); /* mapread */
    assert(omega2_ctx_rd(c, &out, h) == 3 && out == 99); /* mapget */
    assert(omega2_ctx_publish(c, &out, h, 1) == 3 && out == 99); /* mapwrite */
    assert(omega2_ctx_store(c, &out, h) == 3 && out == 99); /* mapset */
    assert(omega2_ctx_drop(c, &out, h) == OMEGA_OK && out == 0);
    out = 99;
    assert(omega2_ctx_address(c, &out, h) == 3 && out == 99);
    assert(omega2_ctx_drop(c, &out, h) == 3 && out == 99);
    assert(omega_native_context_destroy(c) == OMEGA_OK);
    assert(close(fd) == 0);
    puts("NATIVE-CLEANUP PASS quarantine refuses bind/read/write, busy destroy, retry drop then destroy");
    return 0;
}
