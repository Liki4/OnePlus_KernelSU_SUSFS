/* PID 1 tests only its NIC-less VM. --socket-only never changes link state. */
#include "nolibc.h"
#include <asm/byteorder.h>
#include <linux/in.h>
#include <linux/inet_diag.h>
#include <linux/pkt_sched.h>
#include <linux/rtnetlink.h>
#include <linux/tcp.h>

enum { INET = 2, STREAM = 1, NETLINK = 16, DGRAM = 2, BLOCK = 8192 };
static int guest, server;
static struct sockaddr_in addr = {
	.sin_family = INET,
	.sin_addr.s_addr = __constant_htonl(INADDR_LOOPBACK),
};

static void need(int ok, const char *what)
{
	if (!ok) {
		printf("R5-TCP-FAIL %s errno=%d\n", what, errno);
		if (guest && getpid() == 1)
			reboot(RB_POWER_OFF);
		exit(1);
	}
}

static void rtnl(struct nlmsghdr *h)
{
	struct sockaddr_nl kernel = { .nl_family = NETLINK };
	struct { struct nlmsghdr h; struct nlmsgerr ack; } res = {};
	int fd = syscall(__NR_socket, NETLINK, DGRAM, NETLINK_ROUTE);
	need(fd >= 0, "rtnl socket");
	h->nlmsg_seq = 7;
	need(syscall(__NR_sendto, fd, h, h->nlmsg_len, 0, &kernel, sizeof(kernel)) ==
	     h->nlmsg_len, "rtnl send");
	int n = read(fd, &res, sizeof(res));
	need(n >= (int)sizeof(res) && res.h.nlmsg_type == NLMSG_ERROR &&
	     res.h.nlmsg_seq == 7 && res.ack.error == 0, "rtnl ACK");
	close(fd);
}

static void link_up(void)
{
	struct { struct nlmsghdr h; struct ifinfomsg i; } req = {
		.h = { sizeof(req), RTM_NEWLINK, NLM_F_REQUEST | NLM_F_ACK },
		.i = { .ifi_index = 1, .ifi_change = 1, .ifi_flags = 1 },
	};
	rtnl(&req.h);
}

static void loss_on(void)
{
	struct {
		struct nlmsghdr h;
		struct tcmsg tc;
		struct rtattr kind;
		char name[RTA_ALIGN(sizeof("netem"))];
		struct rtattr options;
		struct tc_netem_qopt opt;
	} req = {
		.h = { sizeof(req), RTM_NEWQDISC,
		       NLM_F_REQUEST | NLM_F_ACK | NLM_F_CREATE | NLM_F_REPLACE },
		.tc = { .tcm_ifindex = 1, .tcm_handle = 0x10000, .tcm_parent = TC_H_ROOT },
		.kind = { RTA_LENGTH(sizeof("netem")), TCA_KIND }, .name = "netem",
		.options = { RTA_LENGTH(sizeof(struct tc_netem_qopt)), TCA_OPTIONS },
		.opt = { .limit = 4096, .loss = 0xffffffffU / 100 },
	};
	rtnl(&req.h);
}

static int option(int fd, int key, void *p, unsigned int *n)
{
	return syscall(__NR_getsockopt, fd, IPPROTO_TCP, key, p, n);
}

static void name_is(int fd, const char *want)
{
	char name[32] = {};
	unsigned int n = sizeof(name);
	need(!option(fd, TCP_CONGESTION, name, &n) &&
	     n > 0 && n < sizeof(name) && !strcmp(name, want), "TCP_CONGESTION readback");
}

static int select_cc(int fd, const char *cc)
{
	return syscall(__NR_setsockopt, fd, IPPROTO_TCP, TCP_CONGESTION, cc, strlen(cc));
}

static void transfer(int fd, char *buf, int size, int send)
{
	for (int i = 0; i < size;) {
		int n = send ? write(fd, buf + i, size - i) : read(fd, buf + i, size - i);
		need(n > 0, send ? "write payload" : "read payload");
		i += n;
	}
}

static void payload(int fd, int send, int blocks)
{
	static char buf[BLOCK], expected[BLOCK];
	for (int i = 0; i < BLOCK; i++)
		expected[i] = (char)(i * 19 + 13);
	for (int i = 0; i < blocks; i++) {
		expected[0] = (char)i;
		transfer(fd, send ? expected : buf, BLOCK, send);
		if (!send)
			need(!memcmp(buf, expected, BLOCK), "receiver payload mismatch");
	}
	char sign = send ? 0 : 'K';
	transfer(fd, &sign, 1, !send);
	need(sign == 'K', "receiver acknowledgement");
}

static void flow(const char *first, const char *next, int loss)
{
	int blocks = loss ? 1024 : 64;
	pid_t child = fork();
	need(child >= 0, "fork");
	if (!child) {
		int fd = syscall(__NR_socket, INET, STREAM, 0);
		int mss = 1200;
		close(server);
		need(fd >= 0 && !syscall(__NR_setsockopt, fd, IPPROTO_TCP, TCP_MAXSEG,
					  &mss, sizeof(mss)), "sender setup");
		need(!select_cc(fd, first), "select initial algorithm");
		need(!syscall(__NR_connect, fd, &addr, sizeof(addr)), "connect");
		name_is(fd, first);
		payload(fd, 1, blocks);
		need(!select_cc(fd, next), "switch algorithm on live connection");
		name_is(fd, next);
		payload(fd, 1, blocks);
		struct tcp_info info = {};
		unsigned int n = sizeof(info);
		need(!option(fd, TCP_INFO, &info, &n), "TCP_INFO");
		if (loss)
			need(info.tcpi_total_retrans > 0, "no retransmissions observed");
		if (!strcmp(next, "bbr3")) {
			struct tcp_bbr_info diag = {};
			n = sizeof(diag);
			need(!option(fd, TCP_CC_INFO, &diag, &n) && n == sizeof(diag) &&
			     (diag.bbr_bw_hi || diag.bbr_bw_lo) && diag.bbr_min_rtt,
			     "BBR3 live rate/RTT diagnostics");
		}
		printf("R5-TCP first=%s next=%s verified_bytes=%d retrans=%u\n",
		       first, next, 2 * blocks * BLOCK, info.tcpi_total_retrans);
		close(fd);
		exit(0);
	}
	int rx = syscall(__NR_accept4, server, NULL, NULL, 0);
	need(rx >= 0, "accept");
	payload(rx, 0, blocks);
	payload(rx, 0, blocks);
	close(rx);
	int status;
	need(waitpid(child, &status, 0) == child && WIFEXITED(status) &&
	     !WEXITSTATUS(status), "sender exit");
}

int main(int argc, char **argv)
{
	guest = getpid() == 1;
	if (guest) {
		int fd = open("/dev/ttyAMA0", O_RDWR);
		need(fd >= 0, "guest console");
		dup2(fd, 1);
		dup2(fd, 2);
		link_up();
	} else if (argc != 2 || strcmp(argv[1], "--socket-only")) {
		return 2;
	}
	unsigned int len = sizeof(addr);
	server = syscall(__NR_socket, INET, STREAM, 0);
	need(server >= 0, "listener socket");
	if (guest)
		name_is(server, argc == 2 && !strcmp(argv[1], "bbr3-default") ? "bbr3" : "cubic");
	need(!syscall(__NR_bind, server, &addr, sizeof(addr)) &&
	     !syscall(__NR_getsockname, server, &addr, &len) &&
	     !syscall(__NR_listen, server, 2), "bind loopback");
	int fd = syscall(__NR_socket, INET, STREAM, 0);
	need(fd >= 0, "probe socket");
	int absent = select_cc(fd, "bbr3") != 0;
	if (absent)
		need(errno == ENOENT, "bbr3 selection failed for reason other than absence");
	close(fd);
	if (absent) {
		flow("bbr", "cubic", 0);
		printf("OP13-R5-TCP-BBR3-ABSENT\n");
	} else {
		flow("bbr3", "bbr", 0);
		if (guest)
			loss_on();
		flow("cubic", "bbr3", guest);
		if (guest)
			name_is(server, argc == 2 && !strcmp(argv[1], "bbr3-default") ? "bbr3" : "cubic");
		printf("OP13-R5-TCP-BBR3-PASSED\n");
	}
	if (guest)
		reboot(RB_POWER_OFF);
	return absent ? 3 : 0;
}
