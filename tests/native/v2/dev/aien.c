// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
/* CPU-only oracle: every ioctl uses fd -1. No device is opened.
 * Request/count vectors come from omega-mv seed/host/aien-ioctl-matrix.json. */
#include "omega_native.h"
#include <errno.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/ioctl.h>

/* QEMU10.0.14 rejects these untranslated requests before validating fd -1.
 * This is an explicit emulator oracle, never a native-kernel fallback. */
#ifdef OMEGA_AIEN_QEMU10_ORACLE
#define AIEN_EXPECT_ERRNO ENOTTY
#else
#define AIEN_EXPECT_ERRNO EBADF
#endif

typedef uint32_t (*call_fn)(uint64_t *, uint64_t, uint64_t);
struct check {
    call_fn call;
    unsigned long request;
    uint64_t count, shorter, longer;
};

int main(void) {
    static const struct check checks[] = {
        {omega2_aiinfo, UINT32_C(2154840336), 112, 111, 113},
        {omega2_aialloc, UINT32_C(3224387873), 48, 47, 49},
        {omega2_aifree, UINT32_C(3222815010), 24, 23, 25},
        {omega2_aicreate, UINT32_C(3225960739), 72, 71, 73},
        {omega2_aidrop, UINT32_C(3222815012), 24, 23, 25},
    };
    unsigned char payload[4096] = {0};
    const uint64_t sentinel = UINT64_C(0x123456789abcdef0);
    for (size_t i = 0; i < sizeof checks / sizeof checks[0]; ++i) {
        const struct check *check = &checks[i];
        errno = 0;
        if (ioctl(-1, check->request, payload) != -1 || errno != AIEN_EXPECT_ERRNO)
            return 44;
        int64_t expected = -(int64_t)errno;
        uint64_t result = sentinel;
        if (check->call(&result, -1, check->count) != 0 ||
            (int64_t)result != expected)
            return 41;
        result = sentinel;
        if (check->call(&result, -1, check->shorter) != 3 || result != sentinel)
            return 42;
        result = sentinel;
        if (check->call(&result, -1, check->longer) != 3 || result != sentinel)
            return 43;
    }
#ifdef OMEGA_AIEN_QEMU10_ORACLE
    puts("NATIVE-AIEN-IOCTL EMULATED PASS (five exact ENOTTY C differentials, short/long traps; native/driver NOT_RUN)");
#else
    puts("NATIVE-AIEN-IOCTL PASS (five invalid-fd C differentials, exact short/long traps; driver NOT_RUN)");
#endif
    return 0;
}
