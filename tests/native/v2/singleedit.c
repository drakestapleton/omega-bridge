// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
#include "omega_native.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifdef SINGLE_OM1
#define CALL omega_e3
#elif defined(SINGLE_DEVICE)
#define CALL(result, bytes, count) omega2_ctx_e3(context, result, bytes, count)
#else
#define CALL omega2_e3
#endif
int main(void) {
#ifdef SINGLE_DEVICE
    omega_native_context *context = NULL;
    if (omega_native_context_create(1, &context) != 0)
        return 5;
#endif
    _Alignas(8) unsigned char bytes[8] = {1, 2, 3};
    const unsigned char expected[8] = {1, 2, 3};
    uint64_t result = 99;
    if (CALL(&result, bytes, 3) != 0 || result != 3 ||
        memcmp(bytes, expected, sizeof bytes) != 0)
        return 1;
#ifdef SINGLE_OM1
    if (CALL(&result, NULL, 0) != 32)
        return 2;
#else
    if (CALL(&result, NULL, 0) != 0 || result != 0)
        return 2;
#endif
    if (CALL(NULL, bytes, 3) != 32)
        return 3;
    if (CALL((uint64_t *)bytes, bytes, 3) != 32 ||
        memcmp(bytes, expected, sizeof bytes) != 0)
        return 4;
#ifdef SINGLE_DEVICE
    if (omega_native_context_destroy(context) != 0)
        return 6;
#endif
    puts("SINGLE-EDIT caller PASS length, empty, null-result and alias controls");
    return 0;
}
