/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception */
#define _GNU_SOURCE
#include "omega_native.h"
#include <assert.h>
#include <errno.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/mman.h>
#include <unistd.h>

/* WolframLanguageEvaluator: {2^36,2^36+8192,2^40,2^13-1}
 * -> {68719476736,68719484928,1099511627776,8191}. CPU VA only, no GPU. */
static const uintptr_t foreign_va = UINT64_C(68719476736);
static const uintptr_t owned_va = UINT64_C(68719484928);
static uint64_t handles[4098];
static uint64_t anon_map(omega_native_context *c)
{
    uint64_t h = 0;
    assert(omega2_ctx_anon(c, &h) == OMEGA_OK && (int64_t)h > 0);
    return h;
}
static void drop(omega_native_context *c, uint64_t h)
{
    uint64_t r = 99;
    assert(omega2_ctx_drop(c, &r, h) == OMEGA_OK && r == 0);
}
static void stale(omega_native_context *c, uint64_t h)
{
    uint64_t r = 99;
    assert(omega2_ctx_address(c, &r, h) == 3 && r == 99);
    assert(omega2_ctx_attach(c, &r, h, (uint64_t)-1) == 3 && r == 99);
    assert(omega2_ctx_drop(c, &r, h) == 3 && r == 99);
}
static void *worker(void *p)
{
    omega_native_context *c = p;
    for (unsigned i = 0; i < 256; i++) {
        uint64_t h = anon_map(c), r = 0;
        assert(omega2_ctx_publish(c, &r, h, i) == OMEGA_OK);
        assert(omega2_ctx_fetch(c, &r, h) == OMEGA_OK && r == i + 7);
        drop(c, h);
    }
    return 0;
}
int main(void)
{
    omega_native_context *a = (void *)1, *b = 0;
    assert(omega_native_context_create(0, &a) == OMEGA_BAD_ARG && a == (void *)1);
    assert(omega_native_context_create(4099, &a) == OMEGA_BAD_ARG && a == (void *)1);
    assert(omega_native_context_create(1, 0) == OMEGA_BAD_ARG);
    assert(omega_native_context_destroy(0) == OMEGA_BAD_ARG);
    assert(omega_native_context_create(4098, &a) == OMEGA_OK);
    assert(omega_native_context_create(2, &b) == OMEGA_OK);
    uint64_t r = 99;
    assert(omega2_ctx_anon(0, &r) == OMEGA_BAD_ARG && r == 99);
    uint64_t ah = anon_map(a), bh = anon_map(b);
    assert(ah != bh);
    stale(a, bh);
    stale(b, ah);
    assert(omega_native_context_destroy(a) == OMEGA_CONTEXT_BUSY);
    assert(omega2_ctx_address(a, &r, ah) == OMEGA_OK && r != 0);
    drop(a, ah);
    drop(b, bh);
    for (unsigned i = 0; i < 4098; i++)
        handles[i] = anon_map(a);
    assert(omega2_ctx_anon(a, &r) == OMEGA_OK && (int64_t)r == -EMFILE);
    uint64_t old = handles[0];
    drop(a, old);
    handles[0] = anon_map(a);
    assert(handles[0] != old && (handles[0] & 8191) == (old & 8191));
    stale(a, old);
    for (unsigned i = 0; i < 4098; i++)
        drop(a, handles[i]);
    puts("PASS context capacity4098, exhaustion, reuse, cross-context and live-destroy controls");

    int fd = memfd_create("omega-context-fixture", 0);
    assert(fd >= 0 && ftruncate(fd, 4096) == 0);
    uint32_t *alias = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    assert(alias != MAP_FAILED);
    unsigned char *foreign = mmap((void *)foreign_va, 4096, PROT_READ | PROT_WRITE,
                    MAP_PRIVATE | MAP_ANONYMOUS | MAP_FIXED_NOREPLACE, -1, 0);
    assert(foreign == (void *)foreign_va);
    foreign[0] = 42;
    r = 99;
    assert(omega2_ctx_attach(a, &r, foreign_va, fd) == 3 && r == 99 && foreign[0] == 42);
    assert(omega2_ctx_reserve(a, &r, foreign_va, 4096) == OMEGA_OK && (int64_t)r == -EEXIST);
    assert(foreign[0] == 42);
    ah = anon_map(a);
    assert(omega2_ctx_publish(a, &r, ah, 123) == OMEGA_OK);
    r = 99;
    assert(omega2_ctx_attach(a, &r, ah, fd) == 3 && r == 99);
    assert(omega2_ctx_rd(a, &r, ah) == OMEGA_OK && r == 1);
    drop(a, ah);
    assert(omega2_ctx_reserve(a, &r, owned_va, 4096) == OMEGA_OK && (int64_t)r > 0);
    ah = r;
    assert(omega2_ctx_address(a, &r, ah) == OMEGA_OK && r == owned_va);
    assert(omega_native_context_destroy(a) == OMEGA_CONTEXT_BUSY);
    assert(omega2_ctx_attach(a, &r, ah, fd) == OMEGA_OK && r == 0);
    alias[0] = 0xabcdefu;
    assert(omega2_ctx_rd(a, &r, ah) == OMEGA_OK && r == 0xabcdefu);
    drop(a, ah);
    assert(omega2_ctx_reserve(a, &r, owned_va, 4096) == OMEGA_OK && (int64_t)r > 0);
    ah = r;
    assert(omega2_ctx_attach(a, &r, ah, (uint64_t)-1) == OMEGA_OK && (int64_t)r == -EBADF);
    stale(a, ah);
    unsigned char residency;
    errno = 0;
    assert(mincore((void *)owned_va, 4096, &residency) == -1 && errno == ENOMEM);
    assert(munmap(foreign, 4096) == 0 && munmap(alias, 4096) == 0 && close(fd) == 0);
    puts("PASS owned fixed bind, foreign/data-map refusal, failed-bind retirement and cleanup controls");
    pthread_t x, y;
    assert(pthread_create(&x, 0, worker, a) == 0 && pthread_create(&y, 0, worker, b) == 0);
    assert(pthread_join(x, 0) == 0 && pthread_join(y, 0) == 0);
    assert(omega_native_context_destroy(a) == OMEGA_OK);
    assert(omega_native_context_destroy(b) == OMEGA_OK);
    puts("NATIVE-CONTEXT PASS capacity4098, owned fixed bind, retirement, context ownership and concurrent contexts");
    return 0;
}
