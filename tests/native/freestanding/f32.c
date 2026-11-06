/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
 * Verification oracle only: the implementation is freestanding/f32.om.
 * The full exact-rational WolframLanguageEvaluator queries/results are filed in
 * evidence/native-freestanding-f32/. They derive the binary32 inputs below,
 * non-contracting witness {0,2826960896}, RNE tie 1065353216 and preserved
 * half-minimum-normal 4194304. Non-NaNs compare bit-exact; arithmetic NaNs
 * compare class only using 0x7fffffff AS COMPARISON CANONICALIZATION ONLY.
 * No integer-ABI result is rewritten, and no raw 0/0 NaN payload is asserted. */
#include <float.h>
#include <stdint.h>
#include "omega_native.h"
#define COUNT(a) (sizeof(a) / sizeof((a)[0]))
static const uint32_t inputs[] = {
    0, UINT32_C(2147483648), 1, UINT32_C(8388607), UINT32_C(8388608),
    UINT32_C(1065353216), UINT32_C(3221225472), UINT32_C(2139095039),
    UINT32_C(2139095040), UINT32_C(4286578688), UINT32_C(2147483647),
    UINT32_C(2143363909), UINT32_C(1065353217), UINT32_C(1065353214),
    UINT32_C(3212836864), UINT32_C(4290847557)
};
static uint64_t results[COUNT(inputs) * COUNT(inputs) * 7 + 3];
_Static_assert(sizeof(float) == sizeof(uint32_t) && FLT_RADIX == 2 && FLT_MANT_DIG == 24,
               "binary32 reference required");
static uint32_t comparison_bits(uint32_t bits) {
    const uint32_t exponent = UINT32_C(2139095040), fraction = UINT32_C(8388607);
    return (bits & exponent) == exponent && (bits & fraction) != 0 ?
           UINT32_C(2147483647) : bits;
}
static int matches(uint32_t status, uint64_t got, uint32_t want) {
    return status == OMEGA_OK && got <= UINT32_MAX &&
           comparison_bits((uint32_t)got) == comparison_bits(want);
}
static int exercise(void) {
    const uint32_t nan = UINT32_C(2147483647), payload = UINT32_C(2143363909);
    const uint32_t inf = UINT32_C(2139095040), one = UINT32_C(1065353216);
    if (!matches(0, payload, nan) || !matches(0, UINT32_C(4290847557), nan) ||
        matches(0, inf, nan) || matches(0, one + 1, one) ||
        matches(1, nan, nan) || matches(0, (UINT64_C(1) << 32) | nan, nan)) return 1;
    unsigned pos = 0;
    for (unsigned i = 0; i < COUNT(inputs); ++i)
        for (unsigned j = 0; j < COUNT(inputs); ++j)
            for (unsigned mode = 0; mode < 7; ++mode) {
                union { uint32_t u; float f; } av = {.u = inputs[i]}, bv = {.u = inputs[j]}, want;
                volatile float a = av.f, b = bv.f, c = -1.0f;
                uint64_t expected = 0;
                if (mode == 0) expected = inputs[i];
                else if (mode == 1) want.f = a + b;
                else if (mode == 2) want.f = a / b;
                else if (mode == 3) want.f = -a;
                else if (mode == 4) { volatile float sum = a + b; want.f = sum / 2.0f; }
                else if (mode == 5) { volatile float product = a * b; want.f = product + c; }
                else expected = (a == b ? 1u : 0u) | (a != b ? 2u : 0u) |
                                (a < b ? 4u : 0u) | (a <= b ? 8u : 0u) |
                                (a > b ? 16u : 0u) | (a >= b ? 32u : 0u);
                uint64_t got = 99;
                uint32_t status = omega2_f32bits(&got, mode, inputs[i], inputs[j], UINT32_C(3212836864));
                if (mode == 0 || mode == 6) {
                    if (status != 0 || got != expected) return mode == 0 ? 3 : 2;
                } else if (!matches(status, got, want.u)) return 2;
                results[pos++] = got; /* Preserve raw integer-ABI bits, including arithmetic NaNs. */
            }
    uint64_t got = 99;
    if (omega2_f32bits(&got, 5, UINT32_C(1065353217), UINT32_C(1065353214),
                       UINT32_C(3212836864)) || got != 0) return 4;
    results[pos++] = got;
    if (omega2_f32bits(&got, 1, one, UINT32_C(864026624), 0) || got != one) return 4;
    results[pos++] = got; /* RNE tie: 1 + 2^-24 -> 1, not the next binary32. */
    if (omega2_f32bits(&got, 2, UINT32_C(8388608), UINT32_C(1073741824), 0) ||
        got != UINT32_C(4194304)) return 4;
    results[pos++] = got; /* Subnormals retained: 2^-126 / 2 -> 2^-127. */
    if (pos != COUNT(results)) return 5;
#ifdef OMEGA_F32_WRONG
    if (results[0] != 1) return 90;
#endif
    return 0;
}
#ifdef OMEGA_F32_BARE
#include <asm/unistd.h>
#define STRING_INNER(x) #x
#define STRING(x) STRING_INNER(x)
static long linux_sys3(long number, long a, long b, long c) {
#if defined(__aarch64__)
    register long x0 __asm__("x0") = a;
    register long x1 __asm__("x1") = b;
    register long x2 __asm__("x2") = c;
    register long x8 __asm__("x8") = number;
    __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1), "r"(x2), "r"(x8) : "memory", "cc");
    return x0;
#elif defined(__x86_64__)
    long result;
    __asm__ volatile("syscall" : "=a"(result) : "a"(number), "D"(a), "S"(b), "d"(c)
                     : "rcx", "r11", "memory", "cc");
    return result;
#else
#error "FP32 test startup supports only AArch64 and x86-64 Linux"
#endif
}
int omega_f32_main(void);
int omega_f32_main(void) {
    int status = exercise();
    if (status) return status;
    return linux_sys3(__NR_write, 1, (long)(uintptr_t)results, sizeof(results)) == (long)sizeof(results) ? 0 : 91;
}
#if defined(__aarch64__)
__asm__(".text\n.global _start\n.type _start,%function\n_start:\n"
        "bl omega_f32_main\nmov x8,#" STRING(__NR_exit) "\nsvc #0\nbrk #0\n");
#else
__asm__(".text\n.global _start\n.type _start,@function\n_start:\n"
        "call omega_f32_main\nmov %rax,%rdi\nmov $" STRING(__NR_exit) ",%eax\nsyscall\nud2\n");
#endif
#else
#include <stdio.h>
int main(void) {
    int status = exercise();
    if (status) return status;
    return fwrite(results, 1, sizeof(results), stdout) == sizeof(results) ? 0 : 91;
}
#endif
