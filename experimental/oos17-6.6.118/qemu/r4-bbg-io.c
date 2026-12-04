/* Test a disposable QEMU ramdisk, never a disk passed in by the caller. */
#include "nolibc.h"

int main(int argc, char **argv)
{
	struct stat st;
	char ctx[96] = {}, byte = 0;
	int fd, n, err, control;

	if (argc != 2 || stat("/r4-guest-only", &st) ||
	    stat("/ram-probe", &st) || !S_ISBLK(st.st_mode) ||
	    st.st_rdev != (1U << 8))
		return 1;
	control = !strcmp(argv[1], "control");
	fd = open("/proc/self/attr/current", O_RDONLY);
	if (fd < 0 || read(fd, ctx, sizeof(ctx)-1) < 0 ||
	    strcmp(ctx, "u:r:su:s0"))
		return 2;
	close(fd);
	fd = open("/allowed-file", O_RDWR | O_CREAT, 0600);
	if (fd < 0 || write(fd, "Y", 1) != 1)
		return 3;
	close(fd);
	fd = open("/ram-probe", O_RDWR);
	if (fd < 0 || read(fd, &byte, 1) != 1 || byte || lseek(fd, 0, SEEK_SET))
		return 4;
	n = write(fd, "R", 1);
	err = n < 0 ? errno : 0;
	if (lseek(fd, 0, SEEK_SET) || read(fd, &byte, 1) != 1)
		return 5;
	printf("BBG-IO domain=%s regular=allowed ram_write=%d errno=%d readback=%u\n",
	       ctx, n, err, (unsigned char)byte);
	return control ? !(n == 1 && byte == 'R') : !(n == -1 && err == EPERM && byte == 0);
}
