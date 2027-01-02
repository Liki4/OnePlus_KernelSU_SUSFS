"""Execute the FunctionFS ADB admission code with a deterministic clock and link."""
import subprocess
import tempfile
import unittest
from pathlib import Path


PATCH = Path(__file__).resolve().parents[1] / 'experimental/oos17-6.6.118/r7-usb.patch'
HEADER = 'drivers/usb/gadget/function/usbadb_gate.h'

HARNESS = r'''
#include <assert.h>
#include <errno.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef int64_t ktime_t;
typedef uint64_t u64;
#define WRITE_ONCE(x, v) ((x) = (v))
static ktime_t now;
#define ktime_get() now
#define ktime_add_ms(t, ms) ((t) + (ms) * 1000000LL)
#define READ_ONCE(x) (x)
#define smp_load_acquire(p) (*(p))
#define smp_store_release(p, x) (*(p) = (x))
#define sysfs_emit(buf, ...) snprintf(buf, 4096, __VA_ARGS__)
#define module_param(...)
#define module_param_cb(...)
struct kernel_param;
struct kernel_param_ops { int (*get)(char *, const struct kernel_param *); };
struct ffs_data { const char *dev_name; int wait; };
static struct ffs_data adb = { .dev_name = "adb" };
static struct ffs_data mtp = { .dev_name = "mtp" };
static struct ffs_data other = { .dev_name = "adb2" };
static enum { STABLE, UNPLUG, REPLUG, INTERRUPT } action;
static int wait_for_link(ktime_t duration);
#define wait_event_interruptible_hrtimeout(q, cond, duration) \
    ((cond) ? 0 : wait_for_link(duration))
#include "drivers/usb/gadget/function/usbadb_gate.h"

static int wait_for_link(ktime_t duration)
{
    assert(duration > 0 && duration <= 50000000);
    if (action == INTERRUPT)
        return -512; /* -ERESTARTSYS */
    if (action != STABLE) {
        now += 1000000;
        usbadb_link(&adb, false);
        if (action == REPLUG)
            usbadb_link(&adb, true);
        return 0;
    }
    now += duration;
    return -ETIME;
}

static void status_is(const char *value)
{
    char buf[4096];
    usbadb_status_ops.get(buf, NULL);
    assert(!strcmp(buf, value));
}

/* Execute the allocation block from the f_fs.c postimage, before copy or
 * the second eps_lock check. ffs_free_buffer only sees io_data->buf. */
struct ffs_io_data { void *buf; };
static int allocate(struct ffs_io_data *io_data, char *storage)
{
    int ret = 0;
    char *data;
#define ffs_alloc_buffer(io, len) storage
    /* ALLOCATION */
error_mutex:
    return ret;
}

static void connect_adb(void)
{
    usbadb_new_session(&adb);    /* fresh descriptors, not bulk open */
    usbadb_link(&adb, true);     /* queue ENABLE */
    usbadb_deliver(&adb);        /* ep0 consumes ENABLE */
}

int main(void)
{
    u64 ticket = 0, old;

    /* No configured ADB function: neither charging nor MTP opens it. */
    status_is("closed\n");
    usbadb_link(&mtp, true);
    usbadb_link(&other, true);
    assert(usbadb_admit(&adb, false, &ticket) == -ESHUTDOWN);
    assert(usbadb_admit(&mtp, false, &ticket) == 0 && !ticket);
    assert(usbadb_admit(&other, true, &ticket) == 0 && !ticket);
    assert(!now);

    /* Reconfiguration before first submission, including identical timestamps.
     * A repeated ENABLE must not hand an old worker a fresh ticket. */
    connect_adb();
    usbadb_link(&adb, false);
    usbadb_link(&adb, true);
    usbadb_deliver(&adb);
    assert(usbadb_admit(&adb, false, &ticket) == -ESHUTDOWN && !now);
    usbadb_link(&adb, false);
    usbadb_new_session(&adb);
    usbadb_link(&adb, true);
    assert(usbadb_admit(&adb, false, &ticket) == -ESHUTDOWN);
    /* An ENABLE never dequeued was coalesced by FunctionFS. */
    usbadb_link(&adb, false);
    usbadb_link(&adb, true);
    usbadb_deliver(&adb);
    status_is("settling\n");
    assert(usbadb_admit(&adb, true, &ticket) == -EAGAIN && !now);
    action = INTERRUPT;
    assert(usbadb_admit(&adb, false, &ticket) == -EINTR);
    action = STABLE;
    assert(!usbadb_admit(&adb, false, &ticket) && ticket && now > 0);
    status_is("open\n");
    old = ticket;
    usbadb_link(&mtp, false);
    assert(!usbadb_admit(&adb, true, &ticket) && ticket == old);
    assert(!usbadb_stale(old));
    struct ffs_io_data io = {0};
    char buffer[512];
    assert(allocate(&io, NULL) == -ENOMEM && !io.buf);
    assert(allocate(&io, buffer) == 0);
    usbadb_link(&adb, false);
    status_is("closed\n");
    assert(usbadb_stale(old) && io.buf == buffer);

    /* Later iocbs in one batch must not follow a reused ep across disable. */
    usbadb_link(&adb, true);
    usbadb_new_session(&mtp);
    usbadb_deliver(&mtp);
    assert(usbadb_stale(old));
    assert(usbadb_admit(&adb, false, &ticket) == -ESHUTDOWN);
    usbadb_deliver(&adb);
    assert(usbadb_admit(&adb, false, &ticket) == -ESHUTDOWN);
    usbadb_link(&adb, false);
    connect_adb();
    action = REPLUG;
    assert(usbadb_admit(&adb, false, &ticket) == -ESHUTDOWN);
    status_is("closed\n");
    usbadb_link(&adb, false);
    connect_adb();
    action = UNPLUG;
    assert(usbadb_admit(&adb, false, &ticket) == -ESHUTDOWN);
    status_is("closed\n");
    action = STABLE;
    connect_adb();
    assert(!usbadb_admit(&adb, false, &ticket) && !usbadb_stale(ticket));

    /* Bypass delegates to stock FunctionFS, without losing the next edge. */
    usbadb_gate = false;
    usbadb_link(&adb, false);
    status_is("bypass\n");
    assert(!usbadb_admit(&adb, false, &ticket) && !ticket);
    usbadb_gate = true;
    assert(usbadb_admit(&adb, false, &ticket) == -ESHUTDOWN);
    usbadb_gate = false;
    connect_adb();
    assert(!usbadb_admit(&adb, false, &ticket) && !ticket);
    usbadb_gate = true;
    assert(!usbadb_admit(&adb, false, &ticket) && ticket);
    return 0;
}
'''


class UsbAdbGateTest(unittest.TestCase):
    def test_adb_data_admission(self):
        self.assertTrue(PATCH.is_file(), 'missing r7 USB gate patch')
        diff = PATCH.read_text().split('diff --git ')
        header = next(part for part in diff if part.startswith(f'a/{HEADER} b/{HEADER}\n'))
        io_diff = next(part for part in diff if part.startswith('a/drivers/usb/gadget/function/f_fs.c '))
        after = '\n'.join(line[1:] for line in io_diff.splitlines() if line.startswith((' ', '+')))
        allocation = after[after.find('data = ffs_alloc_buffer('):].partition('if (!io_data->read')[0]
        self.assertIn('data = ffs_alloc_buffer(', allocation, 'missing allocation ownership fix')
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['patch', '-s', '-p1', '--fuzz=0'], input=header.partition('\n')[2],
                           cwd=tmp, text=True, check=True)
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Werror', '-DCONFIG_USBADB_GATE',
                            '-x', 'c', '-', '-o', 'gate-test'], cwd=tmp,
                           input=HARNESS.replace('/* ALLOCATION */', allocation), text=True, check=True)
            subprocess.run(['./gate-test'], cwd=tmp, timeout=5, check=True)


if __name__ == '__main__':
    unittest.main()
