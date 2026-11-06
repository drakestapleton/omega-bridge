// SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
#include "omega_native.h"
#include <assert.h>
#include <stdint.h>
#include <stdio.h>

int main(void) {
    omega_native_context *a = NULL, *b = NULL;
    uint64_t handle = 0, ordinary = 0, result = 99;
    assert(omega_native_context_create(1, &a) == 0);
    assert(omega_native_context_create(1, &b) == 0);
    assert(omega2_ctx_newmap(a, &handle) == 0 && (int64_t)handle > 0);
    assert(omega2_ctx_putmap(a, &result, handle, 7) == 0 && result == 0);
    assert(omega2_ctx_readmap(a, &result, handle) == 0 && result == 7);
    result = 99;
    assert(omega2_ctx_readmap(b, &result, handle) == 3 && result == 99);
    assert(omega_native_context_destroy(a) == 36);

    assert(omega2_newmap(&ordinary) == 0 && (int64_t)ordinary > 0);
    assert(omega2_putmap(&result, ordinary, 9) == 0 && result == 0);
    assert(omega2_readmap(&result, ordinary) == 0 && result == 9);
    result = 99;
    assert(omega2_ctx_readmap(a, &result, ordinary) == 3 && result == 99);
    assert(omega2_readmap(&result, handle) == 3 && result == 99);
    assert(omega2_dropmap(&result, ordinary) == 0 && result == 0);
    assert(omega2_ctx_dropmap(a, &result, handle) == 0 && result == 0);
    assert(omega_native_context_destroy(a) == 0);
    assert(omega_native_context_destroy(b) == 0);
    puts("NATIVE-MULTI-UNIT PASS three Omega inputs, one library, shared default/explicit contexts and foreign-handle refusals");
    return 0;
}
