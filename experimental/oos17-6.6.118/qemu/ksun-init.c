#include "nolibc.h"

#define CMD_SUSFS_SHOW_VERSION 0x555e1
#define CMD_SUSFS_SHOW_ENABLED_FEATURES 0x555e2
#define CMD_SUSFS_SHOW_VARIANT 0x555e3
#define SUSFS_ENABLED_FEATURES_SIZE 8192

struct st_susfs_enabled_features {
	char enabled_features[SUSFS_ENABLED_FEATURES_SIZE];
	int err;
};

struct st_susfs_variant {
	char susfs_variant[16];
	int err;
};

struct st_susfs_version {
	char susfs_version[16];
	int err;
};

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

static int contains_n(const char *haystack, const char *needle)
{
	size_t nlen = strlen(needle);
	for (const char *p = haystack; *p; p++)
		if (!strncmp(p, needle, nlen))
			return 1;
	return 0;
}

static int contains(const char *s)
{
	return contains_n(buf, s);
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
	check(read_text("/proc/sys/kernel/osrelease") > 0 &&
	      contains("6.6.118-android15-8-Liki4Kernel-4k"), "kernel release");

	const char *mods[] = {"/libarc4.ko", "/rfkill.ko", "/bluetooth.ko", "/tls.ko"};
	for (int i = 0; i < 4; i++) {
		int ko = open(mods[i], O_RDONLY);
		long ret = ko < 0 ? -1 : syscall(__NR_finit_module, ko, "", 0);
		check(ko >= 0 && ret == 0, mods[i]);
		if (ko >= 0)
			close(ko);
	}

	static struct st_susfs_version ver_info;
	long ret = syscall(__NR_reboot, 0xDEADBEEF, 0xFAFAFAFA,
	                   CMD_SUSFS_SHOW_VERSION, &ver_info);
	check(ret == 0 && ver_info.err == 0 &&
	      !strcmp(ver_info.susfs_version, "v2.4.0"), "SUSFS version v2.4.0");
	printf("OP13-INFO SUSFS version err=%d version=%s ret=%ld\n",
	       ver_info.err, ver_info.susfs_version, ret);

	static struct st_susfs_variant variant_info;
	ret = syscall(__NR_reboot, 0xDEADBEEF, 0xFAFAFAFA,
	              CMD_SUSFS_SHOW_VARIANT, &variant_info);
	check(ret == 0 && variant_info.err == 0 &&
	      !strcmp(variant_info.susfs_variant, "GKI"), "SUSFS variant GKI");

	static struct st_susfs_enabled_features features;
	ret = syscall(__NR_reboot, 0xDEADBEEF, 0xFAFAFAFA,
	              CMD_SUSFS_SHOW_ENABLED_FEATURES, &features);
	int sus_path = contains_n(features.enabled_features, "CONFIG_KSU_SUSFS_SUS_PATH");
	int uid_filter = contains_n(features.enabled_features, "CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER");
	printf("OP13-INFO SUSFS feature CONFIG_KSU_SUSFS_SUS_PATH=%d\n", sus_path);
	printf("OP13-INFO SUSFS feature CONFIG_KSU_SUSFS_PRIORITY_UID_FILTER=%d\n", uid_filter);
	check(ret == 0 && features.err == 0 && sus_path && uid_filter,
	      "SUSFS enabled features");

	if (failures)
		printf("OP13-KSUN-SUSFS-FAILED\n");
	else
		printf("OP13-KSUN-SUSFS-PASSED\n");
	reboot(RB_POWER_OFF);
	return 1;
}
