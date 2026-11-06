/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception */
#include "omega_native.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
/* Same CPU VA and Wolfram receipt as ../v2/dev/context.c. */
int main(void)
{
    omega_native_context *c = 0;
    uint64_t h = 99, r = 99;
    assert(omega_native_context_create(1, &c) == OMEGA_OK);
    assert(omega2_ctx_reserve(c, &h, UINT64_C(68719484928), 4096) == OMEGA_OK);
    assert((int64_t)h > 0);
    /* The conductor forces cleanup munmap to fail after the real mmap EBADF. */
    assert(omega2_ctx_attach(c, &r, h, (uint64_t)-1) == 3 && r == 99);
    assert(omega2_ctx_address(c, &r, h) == OMEGA_OK && r == UINT64_C(68719484928));
    r = 99;
    assert(omega2_ctx_rd(c, &r, h) == 3 && r == 99);
    assert(omega2_ctx_fetch(c, &r, h) == 3 && r == 99);
    assert(omega2_ctx_publish(c, &r, h, 1) == 3 && r == 99);
    assert(omega2_ctx_attach(c, &r, h, (uint64_t)-1) == 3 && r == 99);
    assert(omega_native_context_destroy(c) == OMEGA_CONTEXT_BUSY);
    assert(omega2_ctx_drop(c, &r, h) == OMEGA_OK && r == 0);
    r = 99;
    assert(omega2_ctx_address(c, &r, h) == 3 && r == 99);
    assert(omega_native_context_destroy(c) == OMEGA_OK);
    puts("NATIVE-X86-CLEANUP PASS quarantine before failing cleanup, access refused, drop retry");
    return 0;
}
