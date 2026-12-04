/* Run inside the disposable Droidspaces guest, not in the Android host. */
#include "nolibc.h"
#include <linux/ipc.h>
#include <linux/mqueue.h>

int main(void)
{
	struct { long type; char data; } msg = { 1, 'V' }, reply = {};
	struct mq_attr attr = { .mq_maxmsg = 2, .mq_msgsize = 1 };
	char out = 0;
	if (getpid() == 1 || open("/parent-ipc", O_RDONLY) < 0)
		return 1;
	int id = syscall(__NR_msgget, IPC_PRIVATE, IPC_CREAT | 0600);
	if (id < 0 || syscall(__NR_msgsnd, id, &msg, 1, IPC_NOWAIT) ||
	    syscall(__NR_msgrcv, id, &reply, 1, 1, IPC_NOWAIT) != 1 ||
	    reply.type != 1 || reply.data != msg.data ||
	    syscall(__NR_msgctl, id, IPC_RMID, NULL))
		return 2;
	int fd = syscall(__NR_mq_open, "r4-vm", O_RDWR | O_CREAT | O_EXCL | O_NONBLOCK,
			 0600, &attr);
	if (fd < 0 || syscall(__NR_mq_timedsend, fd, "P", 1, 0, NULL) ||
	    syscall(__NR_mq_timedreceive, fd, &out, 1, NULL, NULL) != 1 || out != 'P' ||
	    close(fd) || syscall(__NR_mq_unlink, "r4-vm"))
		return 3;
	return 0;
}
