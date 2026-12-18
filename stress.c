/* Bounded native CPU and memory verification. No firmware operations. */
#define _GNU_SOURCE
#include <errno.h>
#include <limits.h>
#include <pthread.h>
#include <sched.h>
#include <signal.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/prctl.h>
#include <time.h>
#include <unistd.h>

enum workload { MIXED, CPU, RAM };
struct task {
    int cpu;
    enum workload mode;
    size_t words;
    unsigned long rounds;
};
static atomic_int failed;
static struct timespec deadline;

static int expired(void) {
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) return 1;
    return now.tv_sec > deadline.tv_sec ||
        (now.tv_sec == deadline.tv_sec && now.tv_nsec >= deadline.tv_nsec);
}

/* Round trips use exact integer and binary-fraction operations. */
static int compute(uint64_t seed) {
    volatile uint64_t x = seed;
    volatile double y = (double)(seed & 65535);
    const double initial = y;
    for (unsigned int i = 1; i <= 16384; i++) {
        x += i;
        x = (x << 13) | (x >> 51);
        x ^= UINT64_C(0xa0761d6478bd642f);
        y += i * 0.125;
    }
    for (unsigned int i = 16384; i; i--) {
        x ^= UINT64_C(0xa0761d6478bd642f);
        x = (x >> 13) | (x << 51);
        x -= i;
        y -= i * 0.125;
    }
    return x == seed && y == initial;
}

static uint64_t pattern(size_t i, uint64_t seed) {
    return (UINT64_C(0x9e3779b97f4a7c15) * (i + seed)) ^ seed;
}

static int memory_round(volatile uint64_t *p, size_t n, uint64_t seed) {
    for (size_t i = 0; i < n; i++) p[i] = pattern(i, seed);
    for (size_t i = 0; i < n; i++) {
        if (p[i] != pattern(i, seed)) return 0;
        p[i] = ~p[i];
    }
    for (size_t i = n; i > 0; i--)
        if (p[i-1] != ~pattern(i-1, seed)) return 0;
    return 1;
}

static void *run(void *data) {
    struct task *t = data;
    cpu_set_t set;
    CPU_ZERO(&set);
    CPU_SET(t->cpu, &set);
    if (pthread_setaffinity_np(pthread_self(), sizeof set, &set) != 0) {
        failed = 1;
        return NULL;
    }
    uint64_t *buf = t->words ? malloc(t->words * sizeof *buf) : NULL;
    if (t->words && !buf) {
        failed = 1;
        return NULL;
    }
    while (!failed && !expired()) {
        uint64_t seed = ((uint64_t)t->cpu << 32) ^ t->rounds;
        if (t->mode != RAM) {
            for (unsigned int k = 0; k < 32; k++)
                if (!compute(seed + k)) { failed = 1; break; }
        }
        if (buf && !memory_round(buf, t->words, seed)) failed = 1;
        t->rounds++;
    }
    free(buf);
    return NULL;
}

static int number(const char *s, int max) {
    if (!s[0] || strspn(s, "0123456789") != strlen(s)) return -1;
    errno = 0;
    long n = strtol(s, NULL, 10);
    return errno || n < 0 || n > max ? -1 : (int)n;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--self-test")) {
        uint64_t words[32];
        return compute(0x13579) && memory_round(words, 32, 7) ? 0 : 1;
    }
    if (argc != 4 || geteuid() == 0) return 2;
    enum workload mode;
    if (!strcmp(argv[1], "cpu")) mode = CPU;
    else if (!strcmp(argv[1], "ram")) mode = RAM;
    else if (!strcmp(argv[1], "mixed")) mode = MIXED;
    else return 2;
    int seconds = number(argv[2], 600);
    int all = !strcmp(argv[3], "all");
    int target = number(argv[3], CPU_SETSIZE - 1);
    if (seconds < 1 || (!all && target < 0)) return 2;

    /* The desktop monitors Tctl and kills this entire process on a stop. */
    pid_t parent = getppid();
    if (parent <= 1 || prctl(PR_SET_PDEATHSIG, SIGKILL) || parent != getppid()) return 2;
    alarm((unsigned)seconds + 5);
    cpu_set_t allowed;
    if (sched_getaffinity(0, sizeof allowed, &allowed)) return 2;
    struct task tasks[CPU_SETSIZE] = {0};
    pthread_t workers[CPU_SETSIZE];
    int count = 0;
    for (int i = 0; i < CPU_SETSIZE; i++)
        if (CPU_ISSET(i, &allowed) && (all || target == i)) tasks[count++].cpu = i;
    if (!count) return 2;
    size_t mib = 512 / count;
    if (mib > 32) mib = 32;
    if (!mib && mode != CPU) return 2;
    if (clock_gettime(CLOCK_MONOTONIC, &deadline)) return 2;
    deadline.tv_sec += seconds;
    int started = 0;
    for (int i = 0; i < count; i++) {
        tasks[i].mode = mode;
        tasks[i].words = mode == CPU ? 0 : mib * 1024 * 1024 / sizeof(uint64_t);
        if (pthread_create(&workers[i], NULL, run, &tasks[i])) { failed = 1; break; }
        started++;
    }
    unsigned long total = 0;
    for (int i = 0; i < started; i++) {
        if (pthread_join(workers[i], NULL)) return 2;
        if (!tasks[i].rounds) failed = 1;
        total += tasks[i].rounds;
    }
    printf("{\"passed\":%s,\"workers\":%d,\"rounds\":%lu}\n",
           failed ? "false" : "true", started, total);
    return failed ? 1 : 0;
}
