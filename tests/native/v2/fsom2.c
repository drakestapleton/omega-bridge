/* A hosted verification caller of the freestanding ABI v2 binding for sha256-om2.om, fsout.om
 * and freestanding/f64.om. The f64 unit keeps integer parameters/results and uses hardware FP
 * only internally. `fsom2 trap` calls a trapping C API wrapper and must not return. */
#include "omega_api_decl.h"
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

/* Four threads hash "abc" concurrently, each on its own stack (no shared runtime state). */
static void *spin(void *arg)
{
    static const uint8_t want[4] = {0xba, 0x78, 0x16, 0xbf};
    uint8_t o[32];
    (void)arg;
    for (int i = 0; i < 2000; i++) {
        memset(o, 0, sizeof o);
        sha256_hash((const uint8_t *)"abc", 3, o);
        if (memcmp(o, want, 4) != 0)
            return (void *)1;
    }
    return 0;
}

static void hex(const char *name, const uint8_t *d)
{
    printf("%s ", name);
    for (int i = 0; i < 32; i++)
        printf("%02x", d[i]);
    printf("\n");
}

static void once(const char *name, const char *m)
{
    uint8_t o[32];
    memset(o, 0xa5, sizeof o);
    sha256_hash((const uint8_t *)m, strlen(m), o);
    hex(name, o);
}

/* WolframLanguageEvaluator:
 * Map[Function[b,{b,Quotient[b,2^63],Mod[Quotient[b,2^52],2^11],Mod[b,2^52]}],
 *     {16^^8000000000000000,1,16^^7ff8000000000001}]
 * -> {{9223372036854775808,1,0,0},{1,0,0,1},{9221120237041090561,0,2047,2251799813685249}}
 * These are negative zero, the least positive subnormal and a quiet NaN with payload.
 * Volatile reference inputs force real C hardware operations, not folded NaN constants. */
/* The x86 backend deliberately implements Arm's positive default NaN, not SSE's
 * negative indefinite. Normalize ONLY the C reference for signed-zero / signed-zero,
 * and only its exact negative-indefinite encoding. Never normalize the Omega result
 * or an operand NaN. Source: omega-mv c6c30fe3 seed/omc/omc.om xfnans/xfdefnan. */
static int floatmatch(uint32_t status, uint64_t got, uint64_t want,
                      unsigned mode, uint64_t a, uint64_t b)
{
    const uint64_t nz = UINT64_C(9223372036854775808);
    if (mode == 1 && (a == 0 || a == nz) && (b == 0 || b == nz) &&
        want == UINT64_C(0xfff8000000000000))
        want = UINT64_C(0x7ff8000000000000);
    return status == 0 && got == want;
}

static int floatbits(void)
{
    union { uint64_t u; double d; } ordinary[] = {{.d = 1.0}, {.d = -2.0}};
    const uint64_t input[] = {
        UINT64_C(9223372036854775808), UINT64_C(1), UINT64_C(9221120237041090561),
        ordinary[0].u, ordinary[1].u
    };
    _Static_assert(sizeof(double) == sizeof(uint64_t), "binary64 reference required");
    const uint64_t indefinite = UINT64_C(0xfff8000000000000);
    const uint64_t canonical = UINT64_C(0x7ff8000000000000);
    const uint64_t nz = input[0];
    if (!floatmatch(0, canonical, indefinite, 1, nz, nz) ||
        floatmatch(0, indefinite, indefinite, 1, nz, nz) ||
        floatmatch(0, input[2], indefinite, 1, nz, nz) ||
        floatmatch(1, canonical, indefinite, 1, nz, nz))
        return 0;
    /* The SAME negative bit pattern is preserved when it is an operand NaN,
     * in either position. A global NaN-sign normalization would fail here. */
    for (unsigned side = 0; side < 2; side++) {
        uint64_t r = 99;
        uint32_t status = omega2_fbits(&r, 0, side ? input[1] : indefinite,
                                       side ? indefinite : input[1]);
        if (!floatmatch(status, r, indefinite, 0, 0, 0))
            return 0;
    }
    for (unsigned i = 0; i < sizeof input / sizeof input[0]; i++)
        for (unsigned j = 0; j < sizeof input / sizeof input[0]; j++)
            for (unsigned mode = 0; mode < 4; mode++) {
                union { uint64_t u; double d; } av = {.u = input[i]}, bv = {.u = input[j]}, want;
                volatile double a = av.d, b = bv.d;
                if (mode == 0)
                    want.d = a + b;
                else if (mode == 1)
                    want.d = a / b;
                else if (mode == 2)
                    want.d = -a;
                else
                    want.d = (a + b) / 2.0;
                uint64_t r = 99;
                uint32_t status = omega2_fbits(&r, mode, input[i], input[j]);
                if (!floatmatch(status, r, want.u, mode, input[i], input[j])) {
                    fprintf(stderr, "floatbits mismatch mode=%u i=%u j=%u status=%u got=%016llx want=%016llx\n",
                            mode, i, j, status, (unsigned long long)r, (unsigned long long)want.u);
                    return 0;
                }
            }
    return 1;
}

static uint8_t million[1000000];

int main(int argc, char **argv)
{
    if (argc > 1 && strcmp(argv[1], "trap") == 0) {
        uint8_t o[16];
        fsout(0, o);
        printf("RETURNED\n");
        return 0;
    }
    once("empty", "");
    once("abc", "abc");
    once("448", "abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq");
    sha256_ctx c;
    uint8_t o[32];
    memset(million, 'a', sizeof million);
    memset(o, 0xa5, sizeof o);
    sha256_init(&c);
    sha256_update(&c, million, 123);
    sha256_update(&c, million + 123, sizeof million - 123);
    sha256_final(&c, o);
    hex("million", o);
    /* A refused argument (a null view of 5 bytes): status 32, the out buffer untouched. */
    uint64_t r = 99;
    memset(o, 0xa5, sizeof o);
    uint32_t s = omega2_sha256_hash(&r, NULL, 5, o);
    int same = 1;
    for (int i = 0; i < 32; i++)
        same &= o[i] == 0xa5;
    printf("badarg %u %d\n", s, same);
    /* Success: the whole out buffer comes back (written byte 7, the rest zero-filled). */
    uint8_t b[16];
    memset(b, 0xaa, sizeof b);
    s = omega2_fsout(&r, 1, b);
    int zero = 1;
    for (int i = 1; i < 16; i++)
        zero &= b[i] == 0;
    printf("outok %u %llu %u %d\n", s, (unsigned long long)r, b[0], zero);
    /* A trap after the out write: nonzero status, the caller's buffer as it was. */
    memset(b, 0xaa, sizeof b);
    s = omega2_fsout(&r, 0, b);
    same = 1;
    for (int i = 0; i < 16; i++)
        same &= b[i] == 0xaa;
    printf("outtrap %u %d\n", s, same);
    pthread_t t[4];
    int bad = 0;
    for (int i = 0; i < 4; i++)
        bad |= pthread_create(&t[i], 0, spin, 0) != 0;
    for (int i = 0; i < 4; i++) {
        void *v = (void *)1;
        bad |= pthread_join(t[i], &v) != 0 || v != 0;
    }
    printf("threads %d\n", !bad);
    int fp = floatbits();
    printf("floatbits %d\n", fp);
    if (!fp)
        return 1;
    return 0;
}
