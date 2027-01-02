#include "nolibc.h"
#include <linux/ioctl.h>
#include <linux/ntsync.h>

static char buf[4096];
static int failures;

static void check(int ok, const char *name)
{
	printf("OP13-%s %s (errno=%d)\n", ok ? "OK" : "FAIL", name, ok ? 0 : errno);
	failures += !ok;
}

static int read_text(const char *path)
{
	int fd = open(path, O_RDONLY);
	int n = fd < 0 ? -1 : read(fd, buf, sizeof(buf) - 1);
	if (fd >= 0)
		close(fd);
	buf[n < 0 ? 0 : n] = 0;
	return n;
}

static int contains(const char *s)
{
	for (const char *p = buf; *p; p++)
		if (!strncmp(p, s, strlen(s)))
			return 1;
	return 0;
}

int main(void)
{
	int tty = open("/dev/ttyAMA0", O_RDWR);
	if (tty >= 0) {
		dup2(tty, 1);
		dup2(tty, 2);
	}
	check(!mount("proc", "/proc", "proc", 0, NULL), "mount proc");
	check(!mount("sysfs", "/sys", "sysfs", 0, NULL), "mount sysfs");
	check(!mount("securityfs", "/sys/kernel/security", "securityfs", 0, NULL), "mount securityfs");
	check(read_text("/proc/sys/kernel/osrelease") > 0 &&
	      contains("6.6.118-android15-8-Liki4Kernel-4k"), "kernel release");
	check(read_text("/sys/kernel/security/lsm") > 0 && contains("baseband_guard"), "Baseband Guard registered");
#ifdef PROBE_R7
	check(read_text("/proc/sdp900ma") > 0 && contains("enabled=1"), "SDP enabled by default");
#else
	check(read_text("/proc/sdp900ma") > 0 && contains("enabled=0"), "SDP is opt-in");
#endif
	check(read_text("/proc/sys/net/ipv4/tcp_available_congestion_control") > 0 && contains("bbr"), "stock BBR");
	int n = read_text("/sys/class/misc/ntsync/dev");
	char *sep = strchr(buf, ':');
	int minor = sep ? atoi(sep + 1) : -1;
	printf("OP13-INFO NTSync sysfs device: %s", buf);
	/* nolibc makedev() only encodes the low eight minor bits. */
	unsigned int m = (unsigned int)minor;
	check(n > 0 && atoi(buf) == 10 && m <= 0xfffff &&
	      !mknod("/dev/ntsync", S_IFCHR | 0600,
		     (10U << 8) | (m & 0xff) | ((m & ~0xffU) << 12)), "NTSync device");
	int fd = open("/dev/ntsync", O_RDWR);
	struct ntsync_sem_args sem = {.count = 1, .max = 3};
	int semfd = fd < 0 ? -1 : ioctl(fd, NTSYNC_IOC_CREATE_SEM, &sem);
	sem.count = sem.max = 0;
	check(semfd >= 0 && !ioctl(semfd, NTSYNC_IOC_SEM_READ, &sem) &&
	      sem.count == 1 && sem.max == 3, "NTSync create/read semaphore");
	check(!mount("tmpfs", "/mnt", "tmpfs", 0, NULL), "mount tmpfs");
	int tmp = open("/mnt/test", O_CREAT | O_RDWR, 0600);
	check(tmp >= 0 && !syscall(__NR_setxattr, "/mnt/test", "trusted.liki4_test", "ok", 2, 0) &&
	      syscall(__NR_getxattr, "/mnt/test", "trusted.liki4_test", buf, sizeof(buf)) == 2 &&
	      !memcmp(buf, "ok", 2), "tmpfs xattr round trip");
	const char *mods[] = {"/libarc4.ko", "/rfkill.ko", "/bluetooth.ko", "/tls.ko"};
	for (int i = 0; i < 4; i++) {
		int ko = open(mods[i], O_RDONLY);
		check(ko >= 0 && !syscall(__NR_finit_module, ko, "", 0), mods[i]);
		if (ko >= 0)
			close(ko);
	}
	printf("OP13-SMOKE-%s\n", failures ? "FAILED" : "PASSED");
	reboot(RB_POWER_OFF);
	return 1;
}
