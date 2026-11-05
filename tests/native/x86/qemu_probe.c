/* QEMU oracle preflight for tests/native/x86/suite.py. Each mode exercises one emulator
 * service the ABI v2 callers depend on, without any Omega code:
 *   maps     the guest reads /proc/self/maps (glibc pthread_getattr_np in Rust and Go
 *            startup does this); QEMU 8.2.2 crashed internally here (MAPERR addr 0x20).
 *   sigframe SIGALRM arrives while RSP is on an mmap'd stack laid out like the runtime's
 *            owned Omega stack (usable bytes above a PROT_NONE guard). The SysV ABI requires
 *            RSP+8 to be 16-byte aligned at handler entry; compiled handlers rely on it for
 *            aligned SSE stores. QEMU 8.2.2 entered handlers misaligned, so the C caller's
 *            reentry handler took #GP and died with SIGSEGV.
 * A mode prints "QEMU-PROBE <mode> ok" and exits 0 only when the service worked; otherwise
 * it exits nonzero, printing what it observed when the guest survives. */
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/mman.h>
#include <sys/time.h>
#include <unistd.h>

#define STACK (8u << 20)
#define GUARD (8u << 20)

/* Written only by on_alarm: RSP at handler entry, then 1. */
volatile uint64_t probe_entry_rsp;
volatile int probe_fired;
static unsigned char *lo, *hi;

/* Call fn with RSP at top (16-byte aligned), then restore the caller's stack. */
void probe_on_stack(void *top, void (*fn)(void));
__asm__(".text\n.globl probe_on_stack\n.type probe_on_stack,@function\nprobe_on_stack:\n"
        "push %rbp\nmov %rsp,%rbp\nmov %rdi,%rsp\ncall *%rsi\nmov %rbp,%rsp\npop %rbp\nret\n"
        ".size probe_on_stack,.-probe_on_stack\n");

/* Assembly, so no compiler prologue moves RSP before it is recorded. */
void on_alarm(int s);
__asm__(".text\n.globl on_alarm\n.type on_alarm,@function\non_alarm:\n"
        "mov %rsp,probe_entry_rsp(%rip)\nmovl $1,probe_fired(%rip)\nret\n"
        ".size on_alarm,.-on_alarm\n");

static void spin(void)
{
    struct itimerval it = {{0, 0}, {0, 2000}};
    setitimer(ITIMER_REAL, &it, 0);
    for (unsigned long k = 0; k < 4000000000ul && !probe_fired; k++)
        __asm__ volatile("" ::: "memory");
}

static int maps(void)
{
    char buf[4096];
    int fd = open("/proc/self/maps", O_RDONLY | O_CLOEXEC);
    ssize_t n = fd < 0 ? -1 : read(fd, buf, sizeof buf - 1);
    if (fd >= 0)
        close(fd);
    if (n <= 0)
        return 1;
    buf[n] = 0;
    return strchr(buf, '-') ? 0 : 1;
}

static int sigframe(void)
{
    unsigned char *p = mmap(0, STACK + GUARD, PROT_READ | PROT_WRITE,
                            MAP_PRIVATE | MAP_ANONYMOUS | MAP_NORESERVE, -1, 0);
    if (p == MAP_FAILED || mprotect(p, GUARD, PROT_NONE) != 0)
        return 1;
    lo = p + GUARD;
    hi = p + GUARD + STACK;
    struct sigaction sa;
    memset(&sa, 0, sizeof sa);
    sa.sa_handler = on_alarm;
    if (sigaction(SIGALRM, &sa, 0) != 0)
        return 1;
    probe_on_stack(hi - 256, spin);
    if (!probe_fired) {
        printf("QEMU-PROBE sigframe: SIGALRM not delivered\n");
        return 1;
    }
    uint64_t rsp = probe_entry_rsp;
    if (rsp <= (uintptr_t)lo || rsp >= (uintptr_t)hi) {
        printf("QEMU-PROBE sigframe: handler ran off the owned stack (rsp %#llx)\n", (unsigned long long)rsp);
        return 1;
    }
    if ((rsp + 8) % 16) {
        printf("QEMU-PROBE sigframe: handler entry RSP+8 misaligned by %llu bytes\n",
               (unsigned long long)((rsp + 8) % 16));
        return 1;
    }
    return 0;
}

int main(int argc, char **argv)
{
    if (argc != 2)
        return 2;
    int rc = !strcmp(argv[1], "maps") ? maps() : !strcmp(argv[1], "sigframe") ? sigframe() : 2;
    if (!rc)
        printf("QEMU-PROBE %s ok\n", argv[1]);
    return rc;
}
