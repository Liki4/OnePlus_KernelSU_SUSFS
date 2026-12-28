/* Diagnostic guest only: the private node is not an Android access test. */
#include "nolibc.h"
#include <linux/ioctl.h>
#include <linux/ntsync.h>

static void stop(const char *result)
{
	printf("%s\n", result);
	reboot(RB_POWER_OFF);
	exit(1);
}

static void require(int ok, const char *stage)
{
	if (!ok) {
		printf("NTSYNC-FAIL %s errno=%d\n", stage, errno);
		stop("OP13-NTSYNC-FAILED");
	}
}

static int read_text(const char *path, char *buf, size_t cap)
{
	int fd = open(path, O_RDONLY);
	if (fd < 0) return -1;
	int n = read(fd, buf, cap - 1);
	close(fd);
	if (n >= 0) buf[n] = 0;
	return n;
}

static __u64 deadline(void)
{
	struct timespec ts;
	require(!syscall(__NR_clock_gettime, CLOCK_MONOTONIC, &ts), "clock");
	return ((__u64)ts.tv_sec + 10) * 1000000000ULL + ts.tv_nsec;
}

int main(void)
{
	int tty = open("/dev/ttyAMA0", O_RDWR);
	if (tty < 0) return 1;
	dup2(tty, 1); dup2(tty, 2);
	require(!mount("proc", "/proc", "proc", 0, NULL), "mount proc");
	require(!mount("sysfs", "/sys", "sysfs", 0, NULL), "mount sysfs");
	struct stat st;
	require(!stat("/sys/class/misc", &st) && S_ISDIR(st.st_mode), "misc class");
	char buf[256];
	int n = read_text("/sys/class/misc/ntsync/dev", buf, sizeof(buf));
	if (n < 0 && errno == ENOENT) stop("OP13-NTSYNC-ABSENT");
	require(n > 0 && !strncmp(buf, "10:", 3) && buf[3] >= '0' && buf[3] <= '9', "registration");
	unsigned int minor = atoi(buf + 3);
	require(minor <= 0xfffff && !mknod("/dev/ntsync", S_IFCHR | 0600,
		(10U << 8) | (minor & 0xff) | ((minor & ~0xffU) << 12)), "private node");
	int dev = open("/dev/ntsync", O_RDWR);
	require(dev >= 0, "open");
	struct ntsync_sem_args sem = {.count = 0, .max = 1};
	int obj = ioctl(dev, NTSYNC_IOC_CREATE_SEM, &sem);
	require(obj >= 0, "create semaphore");
	struct ntsync_wait_args wait = {.objs = (uintptr_t)&obj, .count = 1, .index = ~0U};
	require(ioctl(dev, NTSYNC_IOC_WAIT_ANY, &wait) == -1 && errno == ETIMEDOUT, "empty timeout");
	wait.timeout = deadline();
	pid_t pid = fork();
	require(pid >= 0, "fork");
	if (!pid) exit(ioctl(dev, NTSYNC_IOC_WAIT_ANY, &wait) != 0 || wait.index != 0);

	/* The child's only blocking operation is WAIT_ANY. Signal only after it sleeps. */
	char path[64] = "/proc/";
	utoa_r(pid, path + 6);
	strcpy(path + strlen(path), "/stat");
	int sleeping = 0;
	for (int i = 0; i < 500 && !sleeping; i++) {
		if (read_text(path, buf, sizeof(buf)) > 0) {
			char *end = strrchr(buf, ')');
			sleeping = end && !strncmp(end, ") S ", 4);
		}
		if (!sleeping) msleep(5);
	}
	require(sleeping, "blocked waiter");
	__u32 release = 1;
	require(!ioctl(obj, NTSYNC_IOC_SEM_RELEASE, &release) && release == 0, "release from zero");
	int status;
	require(waitpid(pid, &status, 0) == pid && WIFEXITED(status) && !WEXITSTATUS(status), "waiter acquired index 0");
	struct ntsync_sem_args after = {};
	require(!ioctl(obj, NTSYNC_IOC_SEM_READ, &after) && after.count == 0 && after.max == 1, "token consumed");
	printf("NTSYNC-SEM empty=ETIMEDOUT waiter=sleeping release_previous=%u index=0 final=%u/%u\n", release, after.count, after.max);
	stop("OP13-NTSYNC-PASSED");
	return 0;
}
