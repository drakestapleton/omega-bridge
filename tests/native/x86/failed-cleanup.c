/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception */
#define _GNU_SOURCE
#include "omega_native.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/mman.h>
#include <unistd.h>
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
    assert(omega2_ctx_store(c, &r, h) == 3 && r == 99);
    /* An invalid fd alone cannot distinguish quarantine from a live reservation:
       both would trap on the conductor's forced cleanup error. A valid memfd
       would bind successfully if access=0 were incorrectly left behind. */
    int fd = memfd_create("quarantine-control", 0);
    assert(fd >= 0 && ftruncate(fd, 4096) == 0);
    assert(omega2_ctx_attach(c, &r, h, (uint64_t)fd) == 3 && r == 99);
    assert(close(fd) == 0);
    assert(omega_native_context_destroy(c) == OMEGA_CONTEXT_BUSY);
    assert(omega2_ctx_drop(c, &r, h) == OMEGA_OK && r == 0);
    r = 99;
    assert(omega2_ctx_address(c, &r, h) == 3 && r == 99);
    assert(omega_native_context_destroy(c) == OMEGA_OK);
    puts("NATIVE-X86-CLEANUP PASS quarantine before failing cleanup, access refused, drop retry");
    return 0;
}
