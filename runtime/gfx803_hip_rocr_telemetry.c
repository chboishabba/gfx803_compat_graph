// Process-boundary HIP/ROCr containment for gfx803.
//
// This is deliberately a small LD_PRELOAD boundary. It does not reset hardware
// and it does not claim to observe firmware fences directly. It counts kernel
// submissions and async-copy API calls conservatively, tracks active HIP/HSA
// queues, rechecks amdgpu memory headroom, and publishes an atomic state file.
// Once quarantine or an envelope violation is observed, subsequent submissions
// are refused in this process.

#define _GNU_SOURCE
#include <dlfcn.h>
#include <errno.h>
#include <fcntl.h>
#include <limits.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/file.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <time.h>
#include <unistd.h>

typedef struct { unsigned int x, y, z; } gfx_dim3_t;
typedef void *gfx_stream_t;
typedef void (*gfx_hsa_callback_t)(int, void *, void *);

typedef struct gfx_stream_state {
    gfx_stream_t stream;
    uint64_t dispatches;
    uint64_t copies;
    struct gfx_stream_state *next;
} gfx_stream_state_t;

static pthread_mutex_t state_mutex = PTHREAD_MUTEX_INITIALIZER;
static gfx_stream_state_t default_stream = { 0 };
static gfx_stream_state_t *streams = &default_stream;
static uint64_t pending_dispatches;
static uint64_t pending_copies;
static uint64_t active_queues;
static int local_quarantined;

static const char *state_path(void)
{
    const char *value = getenv("GFX803_TELEMETRY_STATE");
    return value && *value ? value : NULL;
}

static uint64_t env_limit(const char *name, uint64_t fallback)
{
    const char *value = getenv(name);
    char *end = NULL;
    unsigned long long parsed;
    if (!value || !*value)
        return fallback;
    parsed = strtoull(value, &end, 10);
    if (*end || parsed > UINT64_MAX)
        return fallback;
    return (uint64_t)parsed;
}

static int read_u64_file(const char *path, uint64_t *out)
{
    char buf[64];
    char *end = NULL;
    int fd = open(path, O_RDONLY | O_CLOEXEC);
    ssize_t n;
    unsigned long long value;
    if (fd < 0)
        return -1;
    n = read(fd, buf, sizeof(buf) - 1);
    close(fd);
    if (n <= 0 || n >= (ssize_t)sizeof(buf))
        return -1;
    buf[n] = '\0';
    value = strtoull(buf, &end, 0);
    if (end == buf || (*end && *end != '\n'))
        return -1;
    *out = (uint64_t)value;
    return 0;
}

static int state_string(const char *key, char *out, size_t out_size)
{
    FILE *file;
    char line[1024];
    size_t key_len = strlen(key);
    const char *begin;
    const char *end;
    if (!state_path() || out_size < 2)
        return -1;
    file = fopen(state_path(), "re");
    if (!file)
        return -1;
    while (fgets(line, sizeof(line), file)) {
        begin = strstr(line, key);
        if (!begin)
            continue;
        begin += key_len;
        while (*begin == ' ' || *begin == ':' || *begin == '"')
            begin++;
        end = strchr(begin, '"');
        if (!end)
            continue;
        if ((size_t)(end - begin) >= out_size)
            break;
        memcpy(out, begin, (size_t)(end - begin));
        out[end - begin] = '\0';
        fclose(file);
        return 0;
    }
    fclose(file);
    return -1;
}

static int quarantine_value(void)
{
    char path[PATH_MAX];
    uint64_t value;
    const char *env_path = getenv("GFX803_QUARANTINE_PATH");
    if (local_quarantined)
        return 1;
    if (!env_path || !*env_path) {
        if (state_string("quarantine_path", path, sizeof(path)) == 0)
            env_path = path;
    }
    if (!env_path || !*env_path || read_u64_file(env_path, &value) != 0)
        return 1;
    return value != 0;
}

static int memory_headroom_ok(void)
{
    char bdf[64];
    char path[PATH_MAX];
    uint64_t total, used;
    uint64_t min_vram = env_limit("GFX803_MIN_VRAM_FREE_BYTES", 1024ULL * 1024 * 1024);
    uint64_t min_gtt = env_limit("GFX803_MIN_GTT_FREE_BYTES", 512ULL * 1024 * 1024);
    if (state_string("device_bdf", bdf, sizeof(bdf)) != 0)
        return 0;
    snprintf(path, sizeof(path), "/sys/bus/pci/devices/%s/mem_info_vram_total", bdf);
    if (read_u64_file(path, &total) != 0)
        return 0;
    snprintf(path, sizeof(path), "/sys/bus/pci/devices/%s/mem_info_vram_used", bdf);
    if (read_u64_file(path, &used) != 0 || used > total || total - used < min_vram)
        return 0;
    snprintf(path, sizeof(path), "/sys/bus/pci/devices/%s/mem_info_gtt_total", bdf);
    if (read_u64_file(path, &total) != 0)
        return 0;
    snprintf(path, sizeof(path), "/sys/bus/pci/devices/%s/mem_info_gtt_used", bdf);
    if (read_u64_file(path, &used) != 0 || used > total || total - used < min_gtt)
        return 0;
    return 1;
}

static void mark_quarantined_locked(void)
{
    local_quarantined = 1;
}

static gfx_stream_state_t *stream_state_locked(gfx_stream_t stream, int create)
{
    gfx_stream_state_t *current;
    for (current = streams; current; current = current->next)
        if (current->stream == stream)
            return current;
    if (!create)
        return NULL;
    current = calloc(1, sizeof(*current));
    if (!current)
        return NULL;
    current->stream = stream;
    current->next = streams;
    streams = current;
    return current;
}

static void write_state_locked(void)
{
    const char *path = state_path();
    char lock_path[PATH_MAX], temp_path[PATH_MAX];
    char bdf[64] = "unknown";
    char quarantine[PATH_MAX] = "";
    int lock_fd, temp_fd;
    FILE *file;
    struct timespec now;
    if (!path)
        return;
    snprintf(lock_path, sizeof(lock_path), "%s.lock", path);
    snprintf(temp_path, sizeof(temp_path), "%s.tmp.%ld", path, (long)getpid());
    lock_fd = open(lock_path, O_CREAT | O_RDWR | O_CLOEXEC, 0600);
    if (lock_fd < 0 || flock(lock_fd, LOCK_EX) != 0) {
        if (lock_fd >= 0) close(lock_fd);
        return;
    }
    (void)state_string("device_bdf", bdf, sizeof(bdf));
    (void)state_string("quarantine_path", quarantine, sizeof(quarantine));
    temp_fd = open(temp_path, O_CREAT | O_TRUNC | O_WRONLY | O_CLOEXEC, 0600);
    if (temp_fd < 0) {
        flock(lock_fd, LOCK_UN);
        close(lock_fd);
        return;
    }
    file = fdopen(temp_fd, "w");
    if (!file) {
        close(temp_fd);
        unlink(temp_path);
        flock(lock_fd, LOCK_UN);
        close(lock_fd);
        return;
    }
    clock_gettime(CLOCK_REALTIME, &now);
    fprintf(file,
            "{\n  \"schema\": 1,\n  \"gpu_arch\": \"gfx803\",\n"
            "  \"runtime_layer\": \"hip-rocr\",\n"
            "  \"telemetry_source\": \"hip-rocr-interposer+kernel-quarantine\",\n"
            "  \"device_bdf\": \"%s\",\n  \"quarantine_path\": \"%s\",\n"
            "  \"pending_dispatches\": %llu,\n  \"pending_copies\": %llu,\n"
            "  \"active_queues\": %llu,\n  \"device_quarantined\": %s,\n"
            "  \"updated_ns\": %llu\n}\n",
            bdf, quarantine,
            (unsigned long long)pending_dispatches,
            (unsigned long long)pending_copies,
            (unsigned long long)active_queues,
            quarantine_value() ? "true" : "false",
            (unsigned long long)now.tv_sec * 1000000000ULL + (unsigned long long)now.tv_nsec);
    fflush(file);
    fsync(fileno(file));
    fclose(file);
    rename(temp_path, path);
    flock(lock_fd, LOCK_UN);
    close(lock_fd);
}

static int guard_locked(uint64_t add_dispatches, uint64_t add_copies)
{
    if (quarantine_value() || !memory_headroom_ok() ||
        pending_dispatches + add_dispatches > env_limit("GFX803_MAX_PENDING_DISPATCHES", 2) ||
        pending_copies + add_copies > env_limit("GFX803_MAX_PENDING_COPIES", 1)) {
        mark_quarantined_locked();
        write_state_locked();
        return 0;
    }
    return 1;
}

static void account_dispatch_locked(gfx_stream_t stream, int delta)
{
    gfx_stream_state_t *state = stream_state_locked(stream, 1);
    if (!state)
        return;
    if (delta > 0) {
        state->dispatches += (uint64_t)delta;
        pending_dispatches += (uint64_t)delta;
    } else if (state->dispatches >= (uint64_t)(-delta)) {
        state->dispatches -= (uint64_t)(-delta);
        pending_dispatches -= (uint64_t)(-delta);
    }
}

static void account_copy_locked(gfx_stream_t stream, int delta)
{
    gfx_stream_state_t *state = stream_state_locked(stream, 1);
    if (!state)
        return;
    if (delta > 0) {
        state->copies += (uint64_t)delta;
        pending_copies += (uint64_t)delta;
    } else if (state->copies >= (uint64_t)(-delta)) {
        state->copies -= (uint64_t)(-delta);
        pending_copies -= (uint64_t)(-delta);
    }
}

static void clear_stream_locked(gfx_stream_t stream)
{
    gfx_stream_state_t *state = stream_state_locked(stream, 0);
    if (!state)
        return;
    if (pending_dispatches >= state->dispatches)
        pending_dispatches -= state->dispatches;
    else
        pending_dispatches = 0;
    if (pending_copies >= state->copies)
        pending_copies -= state->copies;
    else
        pending_copies = 0;
    state->dispatches = 0;
    state->copies = 0;
}

static void clear_all_locked(void)
{
    gfx_stream_state_t *state;
    pending_dispatches = 0;
    pending_copies = 0;
    for (state = streams; state; state = state->next) {
        state->dispatches = 0;
        state->copies = 0;
    }
}

typedef int (*hip_launch_kernel_fn)(const void *, gfx_dim3_t, gfx_dim3_t,
                                    void **, size_t, gfx_stream_t);
typedef int (*hip_memcpy_async_fn)(void *, const void *, size_t, int, gfx_stream_t);
typedef int (*hip_stream_create_fn)(gfx_stream_t *);
typedef int (*hip_stream_destroy_fn)(gfx_stream_t);
typedef int (*hip_stream_sync_fn)(gfx_stream_t);
typedef int (*hip_device_sync_fn)(void);
typedef int (*hsa_queue_create_fn)(void *, uint32_t, uint32_t, gfx_hsa_callback_t,
                                   void *, uint64_t, uint64_t, void **);
typedef int (*hsa_queue_destroy_fn)(void *);

int hipLaunchKernel(const void *fn, gfx_dim3_t blocks, gfx_dim3_t threads,
                    void **args, size_t shared, gfx_stream_t stream)
{
    static hip_launch_kernel_fn real_fn;
    int result;
    if (!real_fn) real_fn = (hip_launch_kernel_fn)dlsym(RTLD_NEXT, "hipLaunchKernel");
    pthread_mutex_lock(&state_mutex);
    if (!real_fn || !guard_locked(1, 0)) {
        pthread_mutex_unlock(&state_mutex);
        return -1;
    }
    result = real_fn(fn, blocks, threads, args, shared, stream);
    if (result == 0) account_dispatch_locked(stream, 1);
    write_state_locked();
    pthread_mutex_unlock(&state_mutex);
    return result;
}

int hipMemcpyAsync(void *dst, const void *src, size_t bytes, int kind,
                   gfx_stream_t stream)
{
    static hip_memcpy_async_fn real_fn;
    int result;
    if (!real_fn) real_fn = (hip_memcpy_async_fn)dlsym(RTLD_NEXT, "hipMemcpyAsync");
    pthread_mutex_lock(&state_mutex);
    if (!real_fn || !guard_locked(0, 1)) {
        pthread_mutex_unlock(&state_mutex);
        return -1;
    }
    result = real_fn(dst, src, bytes, kind, stream);
    if (result == 0) account_copy_locked(stream, 1);
    write_state_locked();
    pthread_mutex_unlock(&state_mutex);
    return result;
}

int hipStreamCreate(gfx_stream_t *stream)
{
    static hip_stream_create_fn real_fn;
    int result;
    if (!real_fn) real_fn = (hip_stream_create_fn)dlsym(RTLD_NEXT, "hipStreamCreate");
    pthread_mutex_lock(&state_mutex);
    if (!real_fn || quarantine_value()) {
        mark_quarantined_locked();
        write_state_locked();
        pthread_mutex_unlock(&state_mutex);
        return -1;
    }
    result = real_fn(stream);
    if (result == 0) {
        (void)stream_state_locked(*stream, 1);
        active_queues++;
    }
    write_state_locked();
    pthread_mutex_unlock(&state_mutex);
    return result;
}

int hipStreamDestroy(gfx_stream_t stream)
{
    static hip_stream_destroy_fn real_fn;
    int result;
    if (!real_fn) real_fn = (hip_stream_destroy_fn)dlsym(RTLD_NEXT, "hipStreamDestroy");
    result = real_fn ? real_fn(stream) : -1;
    pthread_mutex_lock(&state_mutex);
    if (result == 0 && active_queues)
        active_queues--;
    // Retain outstanding counters if the caller destroyed an unsynchronized stream.
    write_state_locked();
    pthread_mutex_unlock(&state_mutex);
    return result;
}

int hipStreamSynchronize(gfx_stream_t stream)
{
    static hip_stream_sync_fn real_fn;
    int result;
    if (!real_fn) real_fn = (hip_stream_sync_fn)dlsym(RTLD_NEXT, "hipStreamSynchronize");
    result = real_fn ? real_fn(stream) : -1;
    pthread_mutex_lock(&state_mutex);
    if (result == 0) clear_stream_locked(stream);
    else mark_quarantined_locked();
    write_state_locked();
    pthread_mutex_unlock(&state_mutex);
    return result;
}

int hipDeviceSynchronize(void)
{
    static hip_device_sync_fn real_fn;
    int result;
    if (!real_fn) real_fn = (hip_device_sync_fn)dlsym(RTLD_NEXT, "hipDeviceSynchronize");
    result = real_fn ? real_fn() : -1;
    pthread_mutex_lock(&state_mutex);
    if (result == 0) clear_all_locked();
    else mark_quarantined_locked();
    write_state_locked();
    pthread_mutex_unlock(&state_mutex);
    return result;
}

int hsa_queue_create(void *agent, uint32_t size, uint32_t type,
                     gfx_hsa_callback_t callback, void *data,
                     uint64_t private_segment, uint64_t group_segment,
                     void **queue)
{
    static hsa_queue_create_fn real_fn;
    int result;
    if (!real_fn) real_fn = (hsa_queue_create_fn)dlsym(RTLD_NEXT, "hsa_queue_create");
    pthread_mutex_lock(&state_mutex);
    if (!real_fn || quarantine_value()) {
        mark_quarantined_locked();
        write_state_locked();
        pthread_mutex_unlock(&state_mutex);
        return -1;
    }
    result = real_fn(agent, size, type, callback, data, private_segment, group_segment, queue);
    if (result == 0) active_queues++;
    write_state_locked();
    pthread_mutex_unlock(&state_mutex);
    return result;
}

int hsa_queue_destroy(void *queue)
{
    static hsa_queue_destroy_fn real_fn;
    int result;
    if (!real_fn) real_fn = (hsa_queue_destroy_fn)dlsym(RTLD_NEXT, "hsa_queue_destroy");
    result = real_fn ? real_fn(queue) : -1;
    pthread_mutex_lock(&state_mutex);
    if (result == 0 && active_queues)
        active_queues--;
    write_state_locked();
    pthread_mutex_unlock(&state_mutex);
    return result;
}
