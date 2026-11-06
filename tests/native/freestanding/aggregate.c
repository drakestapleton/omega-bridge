/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception
 * Verification oracle only. Every allocator/IR/codec/math operation calls Omega.
 * Static buffers back the actual fixed spans; no heap, TLS or device is needed. */
#include <stdint.h>
#include "omega_native.h"
#define COUNT(a) (sizeof(a) / sizeof((a)[0]))
static uint64_t results[16], registers[4096], fp[2], metadata[104], image[16777216];
static uint64_t instructions[8192], physical[288];
static uint8_t graph[6648836], identifier[32], name[64], text[16777216], code[16384];

static int exercise(void) {
    uint64_t ignored = 77;
    union { double d; uint64_t u; } one = {.d = 1.0};
    registers[0] = 1;
    registers[2] = 128;
    registers[18] = 1;
    if (omega2_ra_run(&results[0], registers, COUNT(registers)) || results[0]) return 1;
    results[1] = registers[3];
    results[2] = registers[19];
    if (results[2] < 2 || results[2] >= registers[2]) return 2;
    if (omega2_ra_ir(&results[3], 0, 0, 1) || results[3]) return 3;
    if (omega2_ra_live(&results[4], 0, 0, 0, 0, 0, 0) || results[4]) return 4;
    fp[1] = 17;
    if (omega2_omhost(&ignored, 0, one.u, 0, fp, COUNT(fp))) return 5;
    results[5] = fp[0];
    results[6] = fp[1];
    /* WolframLanguageEvaluator: {32*16, Log[1]} -> {512, 0}. */
    if (results[5] || results[6] != 17) return 6;
    if (omega2_omgraph(&results[7], graph, COUNT(graph), identifier,
                       COUNT(identifier), 0, 0) || results[7]) return 7;
    results[8] = graph[0];
    if (results[8] != 1) return 8;
    code[512] = 0xa5;
    if (omega2_ampere_enc_sm86(&results[9], instructions, COUNT(instructions),
                              physical, COUNT(physical), 0, 1, code, COUNT(code))) return 9;
    if (results[9] != 512 || code[results[9]] != 0xa5) return 10;
    results[10] = code[0];
    results[11] = code[results[9] - 1];
    metadata[6] = 999; /* Unsupported target: source chk returns refusal 1, before output writes. */
    image[0] = 17;
    if (omega2_cubin_elf(&results[12], metadata, COUNT(metadata), name, COUNT(name),
                         text, COUNT(text), image, COUNT(image)) || results[12] != 1) return 11;
    if (image[0] != 17) return 12;
    results[14] = 99;
    results[13] = omega2_cubin_elf(&results[14], metadata, COUNT(metadata), name,
                                  COUNT(name), text, COUNT(text) - 1, image, COUNT(image));
    if (results[13] != OMEGA_BAD_ARG || results[14] != 99 || image[0] != 17) return 13;
#ifdef OMEGA_AGGREGATE_API_PLAN
    /* WolframLanguageEvaluator:
     * {Mod[128,128],Mod[129,128],Mod[7,2]} -> {0,1,1}.
     * mm: mp=16 Ceiling[17/16], kp=16 Ceiling[19/16], np=8 Ceiling[9/8];
     * {mp,kp,np,2 mp kp,Max[4 mp np,64 8 Ceiling[0/8]],2 kp np,19*9,16^^a5}
     * -> {32,32,16,2048,2048,1024,171,165}. All sizes are bytes/counts as in mm_dims. */
    uint64_t plan[16] = {17, 19, 9};
    const uint64_t wanted[16] = {
        17, 19, 9, 0, 0, 0, 0, 0, 32, 32, 16, 2048, 2048, 1024, 171, 165
    };
    for (unsigned i = 8; i < COUNT(plan); ++i) plan[i] = 0xa5;
    if (omega2_api_policy(&ignored, 1, 1, 128, 0) || ignored != 0) return 14;
    if (omega2_api_policy(&ignored, 1, 1, 129, 0) || ignored != 1) return 14;
    if (omega2_api_policy(&ignored, 3, 7, 2, 64) || ignored != 1) return 14;
    if (omega2_api_mm_plan(&ignored, 0, plan, COUNT(plan)) || ignored != 0) return 15;
    for (unsigned i = 0; i < COUNT(plan); ++i)
        if (plan[i] != wanted[i]) return 15;
    ignored = 99;
    if (omega2_api_mm_plan(&ignored, 0, plan, COUNT(plan) - 1) != OMEGA_BAD_ARG ||
        ignored != 99) return 16;
    for (unsigned i = 0; i < COUNT(plan); ++i)
        if (plan[i] != wanted[i]) return 16;
    /* WolframLanguageEvaluator: complete mode-0 vector -> {8,2,64,0,0,0,0,0,2,1,165,165,165,165,165,165}.
     * Exact per-operator rounded queries in evidence/native-freestanding-f32/
     * derive scale1.5=1074429868, h64/default/Newton=1043900987, h128=1040356334.
     * These are integer-ABI output bits, never canonicalized or rewritten. */
    uint64_t attention[16] = {8, 2, 64};
    const uint64_t at_wanted[16] = {8, 2, 64, 0, 0, 0, 0, 0, 2, 1, 165, 165, 165, 165, 165, 165};
    for (unsigned i = 8; i < COUNT(attention); ++i) attention[i] = 0xa5;
    if (omega2_api_at_plan(&ignored, 0, attention, COUNT(attention)) || ignored != 0) return 17;
    for (unsigned i = 0; i < COUNT(attention); ++i)
        if (attention[i] != at_wanted[i]) return 17;
    attention[0] = 7;
    for (unsigned i = 8; i < COUNT(attention); ++i) attention[i] = 0xa5;
    if (omega2_api_at_plan(&ignored, 0, attention, COUNT(attention)) || ignored != 1) return 18;
    ignored = 99;
    if (omega2_api_at_plan(&ignored, 0, attention, COUNT(attention) - 1) != OMEGA_BAD_ARG ||
        ignored != 99) return 18;
    for (unsigned i = 0; i < COUNT(attention); ++i) {
        uint64_t want = i == 0 ? 7 : i == 1 ? 2 : i == 2 ? 64 : i < 8 ? 0 : 0xa5;
        if (attention[i] != want) return 18;
    }
    for (unsigned i = 0; i < COUNT(attention); ++i) attention[i] = 0;
    attention[0] = 1;
    const uint64_t scales[] = {
        0, UINT64_C(2147483648), UINT64_C(1065353216), UINT64_C(2137108966),
        UINT64_C(2139095039), UINT64_C(2139095040), UINT64_C(3221225472),
        UINT64_C(2147483647), UINT64_C(2143363909)
    };
    for (unsigned i = 0; i < COUNT(scales); ++i) {
        attention[3] = scales[i];
        if (omega2_api_at_plan(&ignored, 7, attention, COUNT(attention)) ||
            ignored != (i < 4 ? 0u : 1u)) return 19;
        for (unsigned j = 0; j < COUNT(attention); ++j) {
            uint64_t want = j == 0 ? 1 : j == 3 ? scales[i] : 0;
            if (attention[j] != want) return 19;
        }
    }
    attention[0] = 64;
    attention[1] = UINT64_C(1069547520); /* binary32 1.5, derived by Wolfram. */
    if (omega2_api_at_plan(&ignored, 22, attention, COUNT(attention)) ||
        ignored != 0 || attention[8] != UINT64_C(1074429868)) return 20;
    attention[1] = 0;
    if (omega2_api_at_plan(&ignored, 22, attention, COUNT(attention)) ||
        ignored != 0 || attention[8] != UINT64_C(1043900987)) return 20;
    attention[2] = 1;
    if (omega2_api_at_plan(&ignored, 22, attention, COUNT(attention)) ||
        ignored != 0 || attention[8] != UINT64_C(1043900987)) return 20;
    if (omega2_api_at_plan(&ignored, 23, attention, COUNT(attention)) ||
        ignored != 0 || attention[8] != UINT64_C(1043900987)) return 20;
    attention[0] = 128;
    if (omega2_api_at_plan(&ignored, 23, attention, COUNT(attention)) ||
        ignored != 0 || attention[8] != UINT64_C(1040356334)) return 20;
    for (unsigned i = 9; i < COUNT(attention); ++i)
        if (attention[i] != 0) return 20;
    results[15] = 1;
#endif
#ifdef OMEGA_AGGREGATE_WRONG
    if (results[0] != 1) return 90;
#endif
    return 0;
}

#ifdef OMEGA_AGGREGATE_BARE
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
#error "aggregate test startup supports only AArch64 and x86-64 Linux"
#endif
}
int omega_aggregate_main(void);
int omega_aggregate_main(void) {
    int status = exercise();
    if (status) return status;
    return linux_sys3(__NR_write, 1, (long)(uintptr_t)results, sizeof(results)) == (long)sizeof(results) ? 0 : 91;
}
/* The kernel's aligned initial stack enters a real ABI call, rather than a C _start
 * with an invented return address. These are test-only Linux entry/exit syscalls. */
#if defined(__aarch64__)
__asm__(".text\n.global _start\n.type _start,%function\n_start:\n"
        "bl omega_aggregate_main\nmov x8,#" STRING(__NR_exit) "\nsvc #0\nbrk #0\n");
#else
__asm__(".text\n.global _start\n.type _start,@function\n_start:\n"
        "call omega_aggregate_main\nmov %rax,%rdi\nmov $" STRING(__NR_exit) ",%eax\nsyscall\nud2\n");
#endif
#else
#include <stdio.h>
int main(void) {
    int status = exercise();
    if (status) return status;
    return fwrite(results, 1, sizeof(results), stdout) == sizeof(results) ? 0 : 91;
}
#endif
