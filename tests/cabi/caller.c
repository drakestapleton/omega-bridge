/* ORACLE: independent C caller for the omega-bridge cabi-1 fixture library.
   Test-only, never shipped. Built by tests/cabi/gate.om against the generated header and .so. */
#include "ombrfx.h"
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <unistd.h>

static int checks, failures;

static void check(int ok, const char *what) {
    checks++;
    if (!ok) {
        failures++;
        printf("FAIL %s\n", what);
    }
}

/* Run fn in a child so a wrapper that writes through a null out pointer is a failed check, not a crashed caller. */
static int isolated(int (*fn)(void)) {
    fflush(stdout);
    pid_t p = fork();
    if (p < 0) return 0;
    if (p == 0) _exit(fn() ? 0 : 1);
    int st = 0;
    if (waitpid(p, &st, 0) != p) return 0;
    return WIFEXITED(st) && WEXITSTATUS(st) == 0;
}

static int null_count(void) { return nvmlDeviceGetCount_v2(NULL) == NVML_ERROR_INVALID_ARGUMENT; }
static int null_handle(void) { return nvmlDeviceGetHandleByIndex_v2(0, NULL) == NVML_ERROR_INVALID_ARGUMENT; }
static int null_name(void) {
    nvmlDevice_t d;
    return nvmlDeviceGetHandleByIndex_v2(0, &d) == NVML_SUCCESS &&
           nvmlDeviceGetName(d, NULL, 64) == NVML_ERROR_INVALID_ARGUMENT;
}
static int null_memory(void) {
    nvmlDevice_t d;
    return nvmlDeviceGetHandleByIndex_v2(0, &d) == NVML_SUCCESS &&
           nvmlDeviceGetMemoryInfo(d, NULL) == NVML_ERROR_INVALID_ARGUMENT;
}
static int null_procs(void) {
    nvmlDevice_t d;
    nvmlProcessInfo_t p[2];
    return nvmlDeviceGetHandleByIndex_v2(0, &d) == NVML_SUCCESS &&
           nvmlDeviceGetComputeRunningProcesses_v2(d, NULL, p) == NVML_ERROR_INVALID_ARGUMENT;
}
static int null_bump(void) { return ombrFxBump(NULL) == NVML_ERROR_INVALID_ARGUMENT; }
static int null_sum(void) { return ombrFxSum(1, NULL) == NVML_ERROR_INVALID_ARGUMENT; }

enum { THREADS = 8, ROUNDS = 2000 };
static const char *stable_invalid;
static nvmlDevice_t dev0;
static int thread_bad[THREADS];

static void *worker(void *arg) {
    int t = (int)(long)arg;
    char name[64];
    for (int i = 0; i < ROUNDS; i++) {
        unsigned long long v = 0;
        if (ombrFxBump(&v) != NVML_SUCCESS || v == 0) thread_bad[t]++;
        if (nvmlErrorString(NVML_ERROR_INVALID_ARGUMENT) != stable_invalid) thread_bad[t]++;
        if (strcmp(stable_invalid, "Invalid Argument") != 0) thread_bad[t]++;
        if ((i & 63) == 0) {
            memset(name, 0, sizeof name);
            if (nvmlDeviceGetName(dev0, name, sizeof name) != NVML_SUCCESS ||
                strcmp(name, "Omega Fixture GPU 0") != 0)
                thread_bad[t]++;
        }
    }
    return NULL;
}

int main(int argc, char **argv) {
    int only_concurrency = argc > 1 && strcmp(argv[1], "concurrency") == 0;
    if (!only_concurrency) {
        /* Count: null and out-parameter publication. */
        check(isolated(null_count), "count null out refused without commit");
        unsigned int count = 0xdeadbeefu;
        check(nvmlDeviceGetCount_v2(&count) == NVML_SUCCESS, "count status");
        check(count == 2, "count published");
        check(nvmlDeviceGetCount(&count) == NVML_SUCCESS, "unversioned alias");

        /* Handles: publication, reuse, out-of-range, null. */
        nvmlDevice_t h0 = NULL, h0b = NULL, h1 = NULL, untouched = (nvmlDevice_t)&count;
        check(nvmlDeviceGetHandleByIndex_v2(0, &h0) == NVML_SUCCESS && h0 != NULL, "handle 0");
        check(nvmlDeviceGetHandleByIndex_v2(0, &h0b) == NVML_SUCCESS && h0b == h0, "handle reuse");
        check(nvmlDeviceGetHandleByIndex_v2(1, &h1) == NVML_SUCCESS && h1 != NULL && h1 != h0, "handle 1");
        check(nvmlDeviceGetHandleByIndex_v2(2, &untouched) == NVML_ERROR_INVALID_ARGUMENT &&
                  untouched == (nvmlDevice_t)&count,
              "out-of-range index refused without commit");
        check(isolated(null_handle), "handle null out refused");

        /* Names: out char with length, short buffer, null, forged handles. */
        char name[64], small[5];
        memset(name, 'x', sizeof name);
        check(nvmlDeviceGetName(h0, name, sizeof name) == NVML_SUCCESS && strcmp(name, "Omega Fixture GPU 0") == 0,
              "name 0");
        check(nvmlDeviceGetName(h1, name, sizeof name) == NVML_SUCCESS && strcmp(name, "Omega Fixture GPU 1") == 0,
              "name 1");
        memset(small, 'y', sizeof small);
        check(nvmlDeviceGetName(h0, small, sizeof small) == NVML_ERROR_INSUFFICIENT_SIZE &&
                  memcmp(small, "yyyyy", 5) == 0,
              "short name buffer refused without commit");
        check(isolated(null_name), "name null out refused");
        nvmlDevice_t forged[4] = {NULL, (nvmlDevice_t)name, (nvmlDevice_t)((char *)h0 + 1),
                                  (nvmlDevice_t)((char *)h1 + 2 * ((char *)h1 - (char *)h0))};
        for (int i = 0; i < 4; i++) {
            memset(name, 'z', sizeof name);
            check(nvmlDeviceGetName(forged[i], name, sizeof name) == NVML_ERROR_INVALID_ARGUMENT && name[0] == 'z',
                  "forged handle refused");
        }

        /* Records. */
        nvmlMemory_t m;
        memset(&m, 0, sizeof m);
        check(nvmlDeviceGetMemoryInfo(h1, &m) == NVML_SUCCESS, "memory status");
        unsigned long long total = 2ull * 1073741824ull, used = 2ull * 4096ull;
        check(m.total == total && m.used == used && m.free == total - used, "memory record fields");
        check(isolated(null_memory), "memory null out refused");

        nvmlProcessInfo_t p[5];
        memset(p, 0xa5, sizeof p);
        unsigned int n = 0;
        check(nvmlDeviceGetComputeRunningProcesses_v2(h1, &n, p) == NVML_ERROR_INSUFFICIENT_SIZE && n == 2,
              "process count probe publishes required count");
        unsigned char guard[sizeof p];
        memset(guard, 0xa5, sizeof guard);
        check(memcmp(p, guard, sizeof p) == 0, "probe leaves records untouched");
        n = 2;
        check(nvmlDeviceGetComputeRunningProcesses_v2(h1, &n, NULL) == NVML_ERROR_INVALID_ARGUMENT,
              "null record array refused");
        n = 5;
        check(nvmlDeviceGetComputeRunningProcesses_v2(h1, &n, p) == NVML_SUCCESS && n == 2, "process list");
        for (unsigned int i = 0; i < 2; i++)
            check(p[i].pid == 1010 + i && p[i].usedGpuMemory == (i + 1ull) * 1048576ull && p[i].gpuInstanceId == 7 &&
                      p[i].computeInstanceId == 9,
                  "process record fields");
        check(memcmp(&p[2], guard, 3 * sizeof p[0]) == 0, "records past the published count untouched");
        check(isolated(null_procs), "process null count refused");

        /* Stable strings. */
        const char *s0 = nvmlErrorString(NVML_SUCCESS), *s2 = nvmlErrorString(NVML_ERROR_INVALID_ARGUMENT);
        check(strcmp(s0, "Success") == 0, "error string success");
        check(strcmp(s2, "Invalid Argument") == 0, "error string invalid");
        check(strcmp(nvmlErrorString(NVML_ERROR_INSUFFICIENT_SIZE), "Insufficient Size") == 0, "error string size");
        check(strcmp(nvmlErrorString(NVML_ERROR_UNKNOWN), "Unknown Error") == 0, "error string fallback");
        check(strcmp(nvmlErrorString((nvmlReturn_t)-5), "Unknown Error") == 0, "error string negative fallback");
        check(nvmlErrorString(NVML_SUCCESS) == s0 && nvmlErrorString(NVML_ERROR_INVALID_ARGUMENT) == s2 &&
                  strcmp(s0, "Success") == 0,
              "error string pointers stable");

        /* Import of a separately generated Omega unit with a uchar view span, a ulong edit span at element
           offset 0 and a ulong view span at element offset 3 of {1,...,6}: k=3, 4+5+6 read, three 7s written back. */
        unsigned long long sum = 0, want = 5 + 3 + 15 + 21;
        for (unsigned int j = 0; j < 512; j++) want += j & 255u;
        check(ombrFxSum(5, &sum) == NVML_SUCCESS && sum == want, "import through omega_fx_sum with uchar and ulong spans");
        check(isolated(null_sum), "sum null out refused");
        check(isolated(null_bump), "bump null out refused");
    }

    /* Concurrency: every caller serialises through FxLock; lost updates mean no lock. */
    unsigned long long before = 0, after = 0;
    check(ombrFxBump(&before) == NVML_SUCCESS, "bump before");
    check(nvmlDeviceGetHandleByIndex_v2(0, &dev0) == NVML_SUCCESS, "worker handle");
    stable_invalid = nvmlErrorString(NVML_ERROR_INVALID_ARGUMENT);
    pthread_t th[THREADS];
    for (long t = 0; t < THREADS; t++) check(pthread_create(&th[t], NULL, worker, (void *)t) == 0, "thread start");
    for (int t = 0; t < THREADS; t++) {
        pthread_join(th[t], NULL);
        check(thread_bad[t] == 0, "concurrent results and string pointers");
    }
    check(ombrFxBump(&after) == NVML_SUCCESS, "bump after");
    unsigned long long lost = before + (unsigned long long)THREADS * ROUNDS + 1 - after;
    printf("concurrency before=%llu after=%llu expected=%llu lost=%llu\n", before, after,
           before + (unsigned long long)THREADS * ROUNDS + 1, lost);
    check(lost == 0, "no lost updates under concurrent calls");

    printf("%s checks=%d failures=%d\n", failures ? "CALLER FAIL" : "CALLER PASS", checks, failures);
    return failures ? 1 : 0;
}
