/* PID 1 only in our RAM-only VM. Capture actual positive pick return, not just
 * the knob, enhanced /proc text or scheduler policy number. */
#include "nolibc.h"
#define CTRL "/proc/hmbird_sched/scx_enable"
#define DT "/sys/firmware/devicetree/base/soc/oplus,hmbird/version_type/type"
#define EV "/tr/events/kprobes/hb_pick/"
static char text[16384];
static char *contains(char *p, const char *s)
{
	for (;*p;p++) if (!strncmp(p,s,strlen(s))) return p;
	return NULL;
}
static int get(const char *name)
{
	int fd=open(name,O_RDONLY), used=0;
	if (fd<0) return -1;
	while (used < sizeof(text)-1) {
		int n=read(fd,text+used,sizeof(text)-1-used);
		if (n<0) { close(fd); return -1; }
		if (!n) break;
		used+=n;
	}
	text[used]=0; close(fd); return used;
}
static int put(const char *name,const char *s)
{
	int fd=open(name,O_WRONLY);
	if (fd<0) { printf("open failed %s errno=%d\n",name,errno);return -1; }
	int n=write(fd,s,strlen(s)), saved=errno;
	close(fd);
	if (n!=strlen(s)) { printf("write failed %s errno=%d\n",name,saved); return -1; }
	return 0;
}
static int class(void)
{
	if (get("/proc/self/sched")<0) return -2;
	char *p=contains(text,"\nhmbird.enabled");
	if (!p) return -1;
	p=strchr(p,':'); if (!p) return -2;
	while (*++p==' ');
	return (*p=='1' || *p=='0') && p[1]=='\n' ? *p-'0' : -2;
}
static int roundtrip(int tx,int rx,int state)
{
	char c='0'+state;
	if (write(tx,&c,1)!=1 || read(rx,&c,1)!=1 || c!='Y') return -1;
	return 0;
}
static int test(void)
{
	if (mount("proc","/proc","proc",0,NULL) || mount("sysfs","/sys","sysfs",0,NULL) ||
	    get("/proc/cmdline")<0 || !contains(text,"HB_PRIVATE_QEMU=1")) return 1;
	int pos=contains(text,"hbcase=positive")!=NULL;
	int control=contains(text,"hbcase=control")!=NULL;
	int gki=contains(text,"hbcase=gki")!=NULL, missing=contains(text,"hbcase=missing")!=NULL;
	if (!pos && !control && !gki && !missing && !contains(text,"hbcase=negative")) return 2;
	if (missing) {
		if (get(DT)!=-1 || errno!=ENOENT) return 2;
	} else if (get(DT)<0 || strcmp(text,pos||control?"HMBIRD_OGKI":gki?"HMBIRD_GKI":"HMBIRD_OGKI_UNKNOWN")) return 2;
	if (!pos) {
		struct stat st;
		if (stat("/proc/hmbird_sched",&st)!=-1 || errno!=ENOENT || class()!=-1 ||
		    syscall(__NR_sched_get_priority_max,7)!=-1 || errno!=EINVAL) return 3;
		if (control)
			puts("HB PASS control: r4 on OGKI DT, no proc/class/policy");
		else if (gki)
			puts("HB PASS gki: GKI DT, no builtin proc/class/policy");
		else if (missing)
			puts("HB PASS missing: no vendor node, no proc/class/policy");
		else
			puts("HB PASS negative: unknown prefix DT, no proc/class/policy");
		return 0;
	}
	if (get(CTRL)<1 || strcmp(text,"0\n") || class()!=0 ||
	    syscall(__NR_sched_get_priority_max,7)!=0) return 4;
	puts("HB OGKI: off, proc and policy recognized");
	if (mount("tracefs","/tr","tracefs",0,NULL)) return 5;
	/* r37 pid offset verified from type info by the host before boot. */
	if (put("/tr/kprobe_events","r:kprobes/hb_pick pick_next_task_hmbird picked=+1560($retval):s32\n")) return 6;
	int a[2],b[2], status;
	if (pipe(a) || pipe(b)) return 7;
	pid_t pid=fork();
	if (pid<0) return 8;
	if (!pid) {
		if (syscall(__NR_setresgid,65534,65534,65534) || syscall(__NR_setresuid,65534,65534,65534)) exit(20);
		for (int i=0;i<3;i++) {
			char c;
			volatile unsigned n=1;
			if (read(a[0],&c,1)!=1) exit(21);
			for (int j=0;j<4096;j++) n=n*1664525+1013904223;
			int cls=class(), policy=syscall(__NR_sched_getscheduler,0);
			printf("HB workload pid=%d uid=%d policy=%d class=%d compute=%u\n",getpid(),getuid(),policy,cls,n);
			c=cls==c-'0' && policy==0 ? 'Y' : 'N';
			if (write(b[1],&c,1)!=1) exit(22);
		}
		exit(0);
	}
	if (roundtrip(a[1],b[0],0)) return 9;
	char filter[48]="picked == ";
	strncat(filter,itoa(pid),sizeof(filter)-strlen(filter)-1);
	if (put(EV"filter",filter) || put(EV"enable","1")) return 10;
	puts("HB guest-only enabling via OGKI proc");
	if (put(CTRL,"1") || roundtrip(a[1],b[0],1)) return 11;
	if (put(CTRL,"0") || roundtrip(a[1],b[0],0) || waitpid(pid,&status,0)!=pid || status) return 12;
	if (put(EV"enable","0") || get("/tr/trace")<0) return 13;
	char *p=contains(text,"hb_pick: "), *q=p?contains(p,"picked="):NULL;
	if (!q || atoi(q+7)!=pid) return 14;
	char *end=strchr(q,'\n');
	if (end) *end=0;
	printf("HB trace: %s\n",p);
	if (class()!=0 || get(CTRL)<1 || strcmp(text,"0\n")) return 15;
	printf("HB PASS positive: HMBIRD pick returned pid=%d; disable restored ACK\n",pid);
	return 0;
}
int main(void)
{
	if (getpid()!=1) return 1;
	int ret=test();
	if (ret) printf("HB FAIL stage=%d errno=%d\n",ret,errno);
	reboot(RB_POWER_OFF); return 1;
}
