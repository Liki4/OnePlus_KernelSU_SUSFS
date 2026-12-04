/* Probe only the new tmpfs mount; no phone partitions or Android policy. */
#include "nolibc.h"
#include <linux/capability.h>
#include <linux/posix_acl.h>
#include <linux/posix_acl_xattr.h>

#define PARENT "/mnt/parent"
#define FILE_PATH PARENT "/file"
enum { reader = 21001, outsider = 21002 };

/* Linux UAPI wire format, on the little-endian arm64 guest. */
static const struct acl_blob {
	struct posix_acl_xattr_header header;
	struct posix_acl_xattr_entry entries[5];
} acl = {
	{ POSIX_ACL_XATTR_VERSION },
	{
		{ ACL_USER_OBJ, ACL_READ | ACL_WRITE, ACL_UNDEFINED_ID },
		{ ACL_USER, ACL_READ, reader },
		{ ACL_GROUP_OBJ, 0, ACL_UNDEFINED_ID },
		{ ACL_MASK, ACL_READ, ACL_UNDEFINED_ID },
		{ ACL_OTHER, 0, ACL_UNDEFINED_ID },
	},
};

static void require(int ok, const char *stage)
{
	if (!ok) {
		printf("TMPFS-FAIL %s errno=%d\n", stage, errno);
		reboot(RB_POWER_OFF);
		exit(1);
	}
}

static int check_access(unsigned int uid)
{
	struct __user_cap_header_struct hdr = { .version = _LINUX_CAPABILITY_VERSION_3 };
	struct __user_cap_data_struct caps[_LINUX_CAPABILITY_U32S_3] = {};
	if (syscall(__NR_setgroups, 0, NULL) || syscall(__NR_setresgid, uid, uid, uid) ||
	    syscall(__NR_setresuid, uid, uid, uid) || syscall(__NR_geteuid) != uid ||
	    syscall(__NR_capget, &hdr, caps) || caps[0].effective || caps[1].effective)
		return 1;

	int fd = open(FILE_PATH, O_RDONLY);
	if (uid == reader) {
		char c;
		if (fd < 0 || read(fd, &c, 1) != 1 || c != 'x')
			return 2;
		close(fd);
	} else if (fd >= 0 || errno != EACCES) {
		return 3;
	}
	return open(FILE_PATH, O_WRONLY) < 0 && errno == EACCES ? 0 : 4;
}

static void check_child(unsigned int uid)
{
	int status;
	pid_t pid = fork();
	require(pid >= 0, "fork");
	if (!pid)
		exit(check_access(uid));
	require(waitpid(pid, &status, 0) == pid && WIFEXITED(status), "wait child");
	printf("TMPFS-ACCESS uid=%u result=%d\n", uid, WEXITSTATUS(status));
	require(WEXITSTATUS(status) == 0, "unprivileged access");
}

int main(void)
{
	int tty = open("/dev/ttyAMA0", O_RDWR);
	if (tty >= 0) { dup2(tty, 1); dup2(tty, 2); }
	require(!mount("tmpfs", "/mnt", "tmpfs", 0, "mode=0755"), "mount");
	umask(0);
	require(!mkdir(PARENT, 0755), "mkdir");
	static const char name[] = "user.op13_probe", value[] = "tmpfs-value";
	int x = syscall(__NR_setxattr, PARENT, name, value, sizeof(value), 0);
	int xerr = x < 0 ? errno : 0;
	int a = syscall(__NR_setxattr, PARENT, "system.posix_acl_default", &acl, sizeof(acl), 0);
	printf("TMPFS-SET xattr_errno=%d default_acl_errno=%d\n", xerr, a < 0 ? errno : 0);
	require(x == 0 && a == 0, "set xattr/default ACL");
	char got[sizeof(value)];
	require(syscall(__NR_getxattr, PARENT, name, got, sizeof(got)) == sizeof(got) &&
		!memcmp(got, value, sizeof(got)), "read back user xattr");

	int fd = open(FILE_PATH, O_CREAT | O_EXCL | O_WRONLY, 0666);
	require(fd >= 0 && write(fd, "x", 1) == 1 && close(fd) == 0, "create child file");
	struct acl_blob inherited;
	require(syscall(__NR_getxattr, FILE_PATH, "system.posix_acl_access", &inherited,
			sizeof(inherited)) == sizeof(inherited) &&
		!memcmp(&acl, &inherited, sizeof(acl)), "inherited ACL differs");
	check_child(reader);
	check_child(outsider);
	printf("OP13-TMPFS-PASSED\n");
	reboot(RB_POWER_OFF);
	return 0;
}
