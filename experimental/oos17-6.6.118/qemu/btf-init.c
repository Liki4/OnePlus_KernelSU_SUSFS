#include "nolibc.h"

int main(void)
{
	static const struct { const char *file, *btf; } mods[] = {
		{"/libarc4.ko", "/sys/kernel/btf/libarc4"}, {"/rfkill.ko", "/sys/kernel/btf/rfkill"},
		{"/bluetooth.ko", "/sys/kernel/btf/bluetooth"}, {"/tls.ko", "/sys/kernel/btf/tls"},
	};
	int tty = open("/dev/ttyAMA0", O_RDWR);
	if (tty >= 0) {
		dup2(tty, 1);
		dup2(tty, 2);
	}
	if (mount("sysfs", "/sys", "sysfs", 0, NULL))
		goto out;
	for (unsigned int i = 0; i < sizeof(mods) / sizeof(mods[0]); ++i) {
		char hdr[4];
		int fd = open(mods[i].file, O_RDONLY);
		if (fd < 0 || syscall(__NR_finit_module, fd, "", 0)) {
			printf("BTF-LOAD-FAIL %s errno=%d\n", mods[i].file, errno);
			goto out;
		}
		close(fd);
		fd = open(mods[i].btf, O_RDONLY);
		int valid = fd >= 0 && read(fd, hdr, sizeof(hdr)) == sizeof(hdr) &&
			    (unsigned char)hdr[0] == 0x9f && (unsigned char)hdr[1] == 0xeb && hdr[2] == 1;
		printf("BTF-RESULT %s loaded=1 readable_v1=%d\n", mods[i].file, valid);
		if (fd >= 0)
			close(fd);
	}
	printf("BTF-PROBE-DONE\n");
out:
	reboot(RB_POWER_OFF);
	return 1;
}
