/* Explicit opt-in on loopback in the NIC-less test guest. */
#include "nolibc.h"
#include <asm/byteorder.h>
#include <asm/socket.h>
#include <linux/in.h>
#include <linux/pkt_sched.h>
#include <linux/rtnetlink.h>

enum { inet = 2, netlink = 16, dgram = 2, lo = 1, handle = 0x10000, count = 8 };
static unsigned int seq;
static union { struct nlmsghdr hdr; char bytes[8192]; } reply;
#ifdef PROBE_FQ_PIE
#define KIND "fq_pie"
#define LABEL "FQ-PIE"
typedef struct tc_fq_pie_xstats app_stats;
#else
#define KIND "pie"
#define LABEL "PIE"
typedef struct tc_pie_xstats app_stats;
#endif
struct counters { struct tc_stats total; app_stats pie; };

static void require(int ok, const char *stage)
{
	if (!ok) {
		printf(LABEL "-FAIL %s errno=%d\n", stage, errno);
		reboot(RB_POWER_OFF);
		exit(1);
	}
}

static int sock(int family)
{
	int fd = syscall(__NR_socket, family, dgram, 0);
	struct timeval timeout = { .tv_sec = 3 };
	require(fd >= 0 && !syscall(__NR_setsockopt, fd, SOL_SOCKET, SO_RCVTIMEO_OLD,
				    &timeout, sizeof(timeout)), "socket/timeout");
	return fd;
}

static void request(int fd, struct nlmsghdr *req, int expected, const char *stage)
{
	struct sockaddr_nl addr = { .nl_family = netlink };
	req->nlmsg_seq = ++seq;
	require(syscall(__NR_sendto, fd, req, req->nlmsg_len, 0, &addr, sizeof(addr))
		== req->nlmsg_len, "netlink send");
	int n = read(fd, &reply, sizeof(reply));
	require(NLMSG_OK(&reply.hdr, n) && reply.hdr.nlmsg_seq == seq, "netlink reply");
	if (reply.hdr.nlmsg_type == NLMSG_ERROR) {
		struct nlmsgerr *ack = NLMSG_DATA(&reply.hdr);
		require(reply.hdr.nlmsg_len >= NLMSG_LENGTH(sizeof(*ack)), "short ack");
		errno = -ack->error;
		require(!ack->error, stage);
	}
	require(reply.hdr.nlmsg_type == expected, stage);
}

static void qdisc(int fd, struct counters *stats)
{
	struct {
		struct nlmsghdr h;
		struct tcmsg tc;
		struct rtattr kind;
		char name[RTA_ALIGN(sizeof(KIND))];
	} req = {
		.h = { sizeof(req), RTM_NEWQDISC,
		       NLM_F_REQUEST | NLM_F_CREATE | NLM_F_REPLACE | NLM_F_ACK },
		.tc = { .tcm_ifindex = lo, .tcm_handle = handle, .tcm_parent = TC_H_ROOT },
		.kind = { RTA_LENGTH(sizeof(KIND)), TCA_KIND }, .name = KIND,
	};
	if (!stats) {
		request(fd, &req.h, NLMSG_ERROR, "attach " KIND);
		return;
	}
	req.h.nlmsg_type = RTM_GETQDISC;
	req.h.nlmsg_flags = NLM_F_REQUEST | NLM_F_ECHO;
	request(fd, &req.h, RTM_NEWQDISC, "get " KIND);
	require(reply.hdr.nlmsg_len >= NLMSG_LENGTH(sizeof(req.tc)), "short tcmsg");
	struct tcmsg *tc = NLMSG_DATA(&reply.hdr);
	require(tc->tcm_ifindex == lo && tc->tcm_handle == handle && tc->tcm_parent == TC_H_ROOT,
		"wrong qdisc");
	int len = TCA_PAYLOAD(&reply.hdr), kind = 0, generic = 0, specific = 0;
	for (struct rtattr *a = TCA_RTA(tc); RTA_OK(a, len); a = RTA_NEXT(a, len)) {
		if (a->rta_type == TCA_KIND && RTA_PAYLOAD(a) == sizeof(KIND))
			kind = !memcmp(RTA_DATA(a), KIND, sizeof(KIND));
		if (a->rta_type == TCA_STATS && RTA_PAYLOAD(a) >= sizeof(stats->total)) {
			memcpy(&stats->total, RTA_DATA(a), sizeof(stats->total));
			generic = 1;
		}
		if (a->rta_type == TCA_XSTATS && RTA_PAYLOAD(a) >= sizeof(stats->pie)) {
			memcpy(&stats->pie, RTA_DATA(a), sizeof(stats->pie));
			specific = 1;
		}
	}
	require(kind && generic && specific, LABEL " identity and both counter sets");
}

int main(void)
{
	int console = open("/dev/ttyAMA0", O_RDWR);
	if (console >= 0) { dup2(console, 1); dup2(console, 2); }
	require(!mount("proc", "/proc", "proc", 0, NULL), "mount proc");
	char val[32] = {};
	int ctl = open("/proc/sys/net/core/default_qdisc", O_RDONLY);
	int n = read(ctl, val, sizeof(val) - 1);
	require(n > 1 && val[n - 1] == '\n', "read default");
	val[n - 1] = 0;
	printf(LABEL "-DEFAULT %s\n", val);
	require(!strcmp(val, "pfifo_fast"), "r1 default qdisc");
	int route = sock(netlink);
	struct { struct nlmsghdr h; struct ifinfomsg i; } up = {
		.h = { sizeof(up), RTM_NEWLINK, NLM_F_REQUEST | NLM_F_ACK },
		.i = { .ifi_index = lo, .ifi_flags = 1, .ifi_change = 1 },
	};
	request(route, &up.h, NLMSG_ERROR, "enable loopback");
	qdisc(route, NULL);
	struct counters a = {}, b = {};
	qdisc(route, &a);
	struct sockaddr_in dst = { .sin_family = inet, .sin_port = __constant_htons(4040),
				  .sin_addr.s_addr = __constant_htonl(INADDR_LOOPBACK) };
	int tx[] = { sock(inet), sock(inet) }, rx = sock(inet);
	require(!syscall(__NR_bind, rx, &dst, sizeof(dst)), "bind UDP");
	for (unsigned int i = 0; i < count; ++i) {
		unsigned int got;
		require(syscall(__NR_sendto, tx[i % 2], &i, sizeof(i), 0, &dst, sizeof(dst)) == sizeof(i),
			"send UDP");
		require(read(rx, &got, sizeof(got)) == sizeof(got) && got == i, "receive UDP");
	}
	qdisc(route, &b);
	printf(LABEL "-COUNTERS delivered=%u packets=%u->%u bytes=%lu->%lu packets_in=%u->%u\n",
	       count, a.total.packets, b.total.packets, (unsigned long)a.total.bytes,
	       (unsigned long)b.total.bytes, a.pie.packets_in, b.pie.packets_in);
	require(b.total.packets >= a.total.packets + count &&
		b.total.bytes >= a.total.bytes + count * sizeof(unsigned int) &&
		b.pie.packets_in >= a.pie.packets_in + count, LABEL " did not enqueue test traffic");
#ifdef PROBE_FQ_PIE
	/* Activations are not the number of distinct or concurrently backlogged flows. */
	printf(LABEL "-FLOW-ACTIVATIONS %u->%u\n", a.pie.new_flow_count, b.pie.new_flow_count);
	require(b.pie.new_flow_count > a.pie.new_flow_count, "no FQ-PIE flow activation");
#endif
	printf("OP13-" LABEL "-PASSED\n");
	reboot(RB_POWER_OFF);
	return 0;
}
