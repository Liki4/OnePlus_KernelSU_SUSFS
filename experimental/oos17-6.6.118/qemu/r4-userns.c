/* Behavioral probe for a disposable VM tmpfs (host or Droidspaces guest). */
#include "nolibc.h"
#include <linux/sched.h>

static int write_map(const char *path, const char *line)
{
	int fd = open(path, O_WRONLY);
	int len = strlen(line);

	if (fd < 0 || write(fd, line, len) != len) {
		printf("USERNS-MAP-FAIL path=%s errno=%d\n", path, errno);
		return -1;
	}
	return close(fd);
}

static int mapped_child(int on)
{
	struct stat before, after, file;
	int fd;

	if (getuid() != 1000 || syscall(__NR_getgid) != 1000)
		return 1;
	if (on && stat("/proc/self/ns/user", &before))
		return 2;
	if (syscall(__NR_unshare, CLONE_NEWUSER) < 0)
		return !on && errno == EINVAL ? 0 : 3;
	if (!on)
		return 4;
	if (stat("/proc/self/ns/user", &after) || before.st_ino == after.st_ino)
		return 5;
	if (write_map("/proc/self/uid_map", "0 1000 1\n") ||
	    write_map("/proc/self/setgroups", "deny\n") ||
	    write_map("/proc/self/gid_map", "0 1000 1\n"))
		return 6;
	if (getuid() || syscall(__NR_getgid))
		return 7;
	fd = open("/probe-tmp/owned", O_CREAT | O_EXCL | O_WRONLY, 0600);
	if (fd < 0 || close(fd) || stat("/probe-tmp/owned", &file) ||
	    file.st_uid || file.st_gid)
		return 8;
	return 0;
}

int main(int argc, char **argv)
{
	struct stat st;
	int on, status;
	pid_t pid;

	if ((argc != 2 && argc != 3) || (strcmp(argv[1], "on") && strcmp(argv[1], "off")) ||
	    stat("/r4-guest-only", &st))
		return 1;
	on = !strcmp(argv[1], "on");
	if (argc == 3 && !strcmp(argv[2], "child")) {
		int step = mapped_child(on);
		if (step)
			printf("USERNS-FAIL stage=%d errno=%d\n", step, errno);
		return step;
	}
	if (argc != 2 || getppid() != 1 || getuid() || chmod("/probe-tmp", 01777))
		return 1;
	pid = fork();
	if (!pid) {
		char *args[] = { "/userns", argv[1], "child", NULL };
		/* Start a normal unprivileged executable: setresuid alone leaves
		 * the old process nondumpable and its proc map files root-owned. */
		if (syscall(__NR_setgroups, 0, NULL) ||
		    syscall(__NR_setresgid, 1000, 1000, 1000) ||
		    syscall(__NR_setresuid, 1000, 1000, 1000))
			return 1;
		execve(args[0], args, environ);
		return 1;
	}
	if (pid < 0 || waitpid(pid, &status, 0) != pid || status)
		return 2;
	if (on && (stat("/probe-tmp/owned", &st) || st.st_uid != 1000 || st.st_gid != 1000))
		return 3;
	puts(on ? "USERNS-MAPPED inner=0:0 outer=1000:1000" : "USERNS-OFF unshare=EINVAL");
	return 0;
}
