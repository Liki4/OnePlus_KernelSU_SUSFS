/* PID 1 in the NIC-less test VM. No host or phone links are accessible. */
#include "nolibc.h"
#include <asm/byteorder.h>
#include <asm/socket.h>
#include <linux/in.h>
#include <linux/pkt_sched.h>
#include <linux/rtnetlink.h>

enum { inet = 2, netlink = 16, dgram = 2, lo = 1, up = 1, handle = 0x10000 };
static unsigned int seq;
static union {
	struct nlmsghdr hdr;
	char bytes[8192];
} reply;

static void need(int ok, const char *stage)
{
	if (!ok) {
		printf("CAKE-FAIL %s errno=%d\n", stage, errno);
		reboot(RB_POWER_OFF);
		exit(1);
	}
}

static int open_socket(int family)
{
	struct timeval timeout = { .tv_sec = 3 };
	int fd = syscall(__NR_socket, family, dgram, 0);

	need(fd >= 0, "socket");
	need(!syscall(__NR_setsockopt, fd, SOL_SOCKET, SO_RCVTIMEO_OLD,
		      &timeout, sizeof(timeout)), "receive timeout");
	return fd;
}

static void request(int fd, struct nlmsghdr *msg, int expected, const char *stage)
{
	struct sockaddr_nl kernel = { .nl_family = netlink };
	int n;

	msg->nlmsg_seq = ++seq;
	need(syscall(__NR_sendto, fd, msg, msg->nlmsg_len, 0, &kernel, sizeof(kernel))
	     == msg->nlmsg_len, "send netlink request");
	n = read(fd, &reply, sizeof(reply));
	need(NLMSG_OK(&reply.hdr, n) && reply.hdr.nlmsg_seq == seq, "netlink reply");
	if (reply.hdr.nlmsg_type == NLMSG_ERROR) {
		struct nlmsgerr *ack = NLMSG_DATA(&reply.hdr);

		need(reply.hdr.nlmsg_len >= NLMSG_LENGTH(sizeof(*ack)), "short ACK");
		if (ack->error)
			errno = -ack->error;
		need(!ack->error, stage);
	}
	need(reply.hdr.nlmsg_type == expected, stage);
}

static void loopback_up(int fd)
{
	struct {
		struct nlmsghdr h;
		struct ifinfomsg i;
	} req = {
		.h = { sizeof(req), RTM_NEWLINK, NLM_F_REQUEST | NLM_F_ACK },
		.i = { .ifi_index = lo, .ifi_change = up, .ifi_flags = up },
	};
	request(fd, &req.h, NLMSG_ERROR, "bring up loopback");
}

static void cake(int fd, struct tc_stats *stats)
{
	struct {
		struct nlmsghdr h;
		struct tcmsg tc;
		struct rtattr kind;
		char name[RTA_ALIGN(sizeof("cake"))];
	} req = {
		.h = { sizeof(req), RTM_NEWQDISC,
		       NLM_F_REQUEST | NLM_F_ACK | NLM_F_CREATE | NLM_F_REPLACE },
		.tc = { .tcm_ifindex = lo, .tcm_handle = handle, .tcm_parent = TC_H_ROOT },
		.kind = { RTA_LENGTH(sizeof("cake")), TCA_KIND },
		.name = "cake",
	};
	if (!stats) {
		request(fd, &req.h, NLMSG_ERROR, "attach CAKE");
		return;
	}
	req.h.nlmsg_type = RTM_GETQDISC;
	req.h.nlmsg_flags = NLM_F_REQUEST | NLM_F_ECHO;
	request(fd, &req.h, RTM_NEWQDISC, "get CAKE");
	need(reply.hdr.nlmsg_len >= NLMSG_LENGTH(sizeof(req.tc)), "short tcmsg");
	struct tcmsg *tc = NLMSG_DATA(&reply.hdr);
	need(tc->tcm_ifindex == lo && tc->tcm_handle == handle &&
	     tc->tcm_parent == TC_H_ROOT, "wrong qdisc");
	int len = TCA_PAYLOAD(&reply.hdr), kind_ok = 0, stats_ok = 0;
	for (struct rtattr *a = TCA_RTA(tc); RTA_OK(a, len); a = RTA_NEXT(a, len)) {
		if (a->rta_type == TCA_KIND)
			kind_ok = RTA_PAYLOAD(a) == sizeof("cake") &&
				  !memcmp(RTA_DATA(a), "cake", sizeof("cake"));
		if (a->rta_type == TCA_STATS && RTA_PAYLOAD(a) >= sizeof(*stats)) {
			memcpy(stats, RTA_DATA(a), sizeof(*stats));
			stats_ok = 1;
		}
	}
	need(kind_ok && stats_ok, "CAKE identity and counters");
}

int main(void)
{
	const struct sockaddr_in dst = {
		.sin_family = inet, .sin_port = __constant_htons(4040),
		.sin_addr.s_addr = __constant_htonl(INADDR_LOOPBACK),
	};
	struct tc_stats before, after;
	char default_qdisc[32] = {};
	int console = open("/dev/ttyAMA0", O_RDWR);
	if (console >= 0) {
		dup2(console, 1);
		dup2(console, 2);
	}
	need(!mount("proc", "/proc", "proc", 0, NULL), "mount proc");
	int sysctl = open("/proc/sys/net/core/default_qdisc", O_RDONLY);
	int n = read(sysctl, default_qdisc, sizeof(default_qdisc) - 1);
	need(n > 1 && default_qdisc[n - 1] == '\n', "read default qdisc");
	default_qdisc[n - 1] = 0;
	printf("CAKE-DEFAULT %s\n", default_qdisc);
	need(strcmp(default_qdisc, "cake") != 0, "CAKE unexpectedly default");

	int route = open_socket(netlink);
	loopback_up(route);
	cake(route, NULL);
	cake(route, &before);
	int receiver = open_socket(inet), sender = open_socket(inet);
	need(!syscall(__NR_bind, receiver, &dst, sizeof(dst)), "bind UDP");
	for (unsigned int i = 0; i < 8; i++) {
		unsigned int got;
		need(syscall(__NR_sendto, sender, &i, sizeof(i), 0, &dst, sizeof(dst))
		     == sizeof(i), "send UDP");
		need(read(receiver, &got, sizeof(got)) == sizeof(got) && got == i, "receive UDP");
	}
	cake(route, &after);
	printf("CAKE-COUNTERS packets=%u->%u bytes=%lu->%lu\n",
	       before.packets, after.packets, (unsigned long)before.bytes, (unsigned long)after.bytes);
	need(after.packets >= before.packets + 8 && after.bytes >= before.bytes + 8 * sizeof(int),
	     "CAKE did not count delivered traffic");
	printf("OP13-CAKE-PASSED\n");
	reboot(RB_POWER_OFF);
	return 0;
}
