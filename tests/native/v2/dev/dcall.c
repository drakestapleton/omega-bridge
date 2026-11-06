/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception */
#define _GNU_SOURCE
#include "omega_native.h"
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>

/* WolframLanguageEvaluator: IntegerString[3224389163,16] -> "c030462b";
 * IntegerString[3223340587,16] -> "c020462b"; IntegerString[21531,16] -> "541b".
 * The libc FIONREAD value is checked below, not assumed from the generated code. */
/* WolframLanguageEvaluator: UnitConvert[Quantity[1,"Seconds"],"Nanoseconds"]
 * -> Quantity[1000000000,"Nanoseconds"]. */
static int64_t ns(clockid_t id)
{
    struct timespec t;
    assert(clock_gettime(id, &t) == 0);
    return (int64_t)t.tv_sec * 1000000000 + t.tv_nsec;
}
static uint64_t expected;
static unsigned char *shared;
static void *consume(void *unused)
{
    (void)unused;
    int64_t deadline = ns(CLOCK_MONOTONIC) + 1000000000;
    while (!atomic_load_explicit((_Atomic uint32_t *)shared, memory_order_acquire))
        assert(ns(CLOCK_MONOTONIC) < deadline);
    uint64_t payload;
    memcpy(&payload, shared + 8, sizeof(payload));
    assert(payload == expected);
    for (unsigned i = 16; i < 32; ++i) assert(shared[i] == 7);
    return NULL;
}
static int64_t neg_ioctl(int fd, unsigned long req, void *p)
{
    errno = 0;
    int r = ioctl(fd, req, p);
    return r < 0 ? -errno : r;
}
int main(void)
{
    uint64_t r = 0;
    int p[2], count;
    assert(pipe(p) == 0);
    assert(write(p[1], "hello", 5) == 5);
    assert(FIONREAD == 21531);
    assert(ioctl(p[0], FIONREAD, &count) == 0 && count == 5);
    assert(omega2_nread(&r, p[0]) == 0 && (int64_t)r == count);
    assert(omega2_nread(&r, -1) == 0 && (int64_t)r == -EBADF);
    close(p[0]); close(p[1]);
    int fd = open("/dev/null", O_RDWR | O_CLOEXEC);
    assert(fd >= 0);
    unsigned char b[48] = {0};
    int64_t ref = neg_ioctl(fd, 0xc030462bUL, b);
    assert(ref == -ENOTTY);
    assert(omega2_ctl(&r, fd) == 0 && (int64_t)r == ref);
    ref = neg_ioctl(fd, 0xc020462bUL, b);
    assert(ref == -ENOTTY);
    assert(omega2_call(&r, fd) == 0 && (int64_t)r == ref);
    ref = neg_ioctl(fd, 75, b);
    assert(ref == -ENOTTY);
    assert(omega2_uvm(&r, fd) == 0 && (int64_t)r == ref);
    close(fd);

    fd = memfd_create("omega-bridge-fake-device", MFD_CLOEXEC);
    assert(fd >= 0 && ftruncate(fd, 4096) == 0);
    shared = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    assert(shared != MAP_FAILED);
    uint64_t h, address;
    assert(omega2_mapping(&h, fd) == 0 && (int64_t)h > 0);
    assert(omega2_address(&address, (int64_t)h) == 0 && address != 0);
    expected = UINT64_C(0x0123456789abcdef);
    pthread_t reader;
    assert(pthread_create(&reader, NULL, consume, NULL) == 0);
    assert(omega2_publish(&r, (int64_t)h, expected) == 0 && r == 0);
    assert(pthread_join(reader, NULL) == 0);
    assert(omega2_fetch(&r, (int64_t)h) == 0 && r == expected + 7);
    assert(omega2_rd(&r, (int64_t)h) == 0 && r == 1);
    assert(omega2_drop(&r, (int64_t)h) == 0 && r == 0);
    r = 99;
    assert(omega2_rd(&r, (int64_t)h) == 3 && r == 99);
    assert(omega2_drop(&r, (int64_t)h) == 3 && r == 99);
    assert(omega2_address(&r, (int64_t)h) == 3 && r == 99);
    munmap(shared, 4096); close(fd);

    uint64_t handles[128];
    for (unsigned i = 0; i < 128; ++i)
        assert(omega2_anon(&handles[i]) == 0 && (int64_t)handles[i] > 0);
    assert(omega2_anon(&r) == 0 && (int64_t)r == -EMFILE);
    for (unsigned i = 0; i < 128; ++i)
        assert(omega2_drop(&r, (int64_t)handles[i]) == 0 && r == 0);
    int64_t lo = ns(CLOCK_MONOTONIC);
    assert(omega2_mono(&r) == 0 && (int64_t)r >= lo && (int64_t)r <= ns(CLOCK_MONOTONIC));
    lo = ns(CLOCK_REALTIME);
    assert(omega2_wall(&r) == 0 && (int64_t)r >= lo && (int64_t)r <= ns(CLOCK_REALTIME));
    assert(omega2_pause(&r, 1000) == 0 && r == 0);
    r = 99;
    assert(omega2_pause(&r, -1) == 3 && r == 99);
    puts("NATIVE-DEVICE PASS pipe/ioctl C differential, memfd doorbell, stale/exhaustion, clocks");
    return 0;
}
