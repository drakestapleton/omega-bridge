/* SPDX-License-Identifier: Apache-2.0 WITH LLVM-exception */
#define _GNU_SOURCE
/* White-box oracle only: production consumers include omega_native.h. */
#include "omega_native.c"
#include <assert.h>
#include <stdio.h>
#include <sys/wait.h>
#include <unistd.h>
static void cannot_write(const ombr_rt *rt)
{
    pid_t pid = fork();
    assert(pid >= 0);
    if (pid == 0) {
        const void *volatile *entry = (const void *volatile *)(uintptr_t)rt;
        entry[31] = 0;
        _exit(0);
    }
    int status;
    assert(waitpid(pid, &status, 0) == pid);
    assert(WIFSIGNALED(status) && (WTERMSIG(status) == SIGSEGV || WTERMSIG(status) == SIGBUS));
}
int main(void)
{
    omega_native_context *c = 0;
    assert(omega_native_context_create(1, &c) == OMEGA_OK);
    cannot_write(c->rt);
    cannot_write(&ombr_rt_table);
    assert(omega_native_context_destroy(c) == OMEGA_OK);
    puts("NATIVE-CONTEXT-RO PASS default and explicit dispatch tables reject writes");
    return 0;
}
