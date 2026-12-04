// PID 1 in the NIC-less test guest. Never alter the host or phone firewall.
package main

import (
	"bytes"
	"encoding/binary"
	"fmt"
	"net"
	"os"
	"os/exec"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

type family struct {
	network, addr, tool, target, option                                 string
	af, level, sendOpt, recvOpt, cmsg, revisionOpt, original, rewritten int
}

var families = []family{
	{"udp4", "127.0.0.1", "iptables-legacy", "TTL", "--ttl-set", syscall.AF_INET, syscall.IPPROTO_IP, syscall.IP_TTL, syscall.IP_RECVTTL, syscall.IP_TTL, 67, 61, 37},
	{"udp6", "::1", "ip6tables-legacy", "HL", "--hl-set", syscall.AF_INET6, syscall.IPPROTO_IPV6, syscall.IPV6_UNICAST_HOPS, syscall.IPV6_RECVHOPLIMIT, syscall.IPV6_HOPLIMIT, 69, 59, 29},
}

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func command(path string, args ...string) error {
	output, err := exec.Command(path, args...).CombinedOutput()
	if err != nil {
		return fmt.Errorf("%s %v: %w: %s", path, args, err, output)
	}
	return nil
}

func (f family) rule(action string) error {
	return command("/usr/sbin/"+f.tool, "-t", "mangle", action, "OUTPUT", "-o", "lo",
		"-d", f.addr, "-p", "udp", "-j", f.target, f.option, fmt.Sprint(f.rewritten))
}

// Kernel UAPI: IPT/IP6T_SO_GET_REVISION_TARGET and struct xt_get_revision.
// A failed CLI install alone could just mean a missing userspace extension.
func (f family) revision() syscall.Errno {
	fd, err := syscall.Socket(f.af, syscall.SOCK_RAW, syscall.IPPROTO_RAW)
	check(err)
	defer syscall.Close(fd)
	var rev [30]byte // name[29] followed by revision zero
	copy(rev[:29], f.target)
	size := uint32(len(rev))
	_, _, errno := syscall.Syscall6(syscall.SYS_GETSOCKOPT, uintptr(fd), uintptr(f.level),
		uintptr(f.revisionOpt), uintptr(unsafe.Pointer(&rev[0])), uintptr(unsafe.Pointer(&size)), 0)
	return errno
}

func socketOption(conn *net.UDPConn, level, option, value int) {
	raw, err := conn.SyscallConn()
	check(err)
	var result error
	check(raw.Control(func(fd uintptr) { result = syscall.SetsockoptInt(int(fd), level, option, value) }))
	check(result)
}

func (f family) sample(rx, tx *net.UDPConn, phase string, want int) {
	payload := []byte(f.network + ":" + phase)
	n, err := tx.Write(payload)
	check(err)
	if n != len(payload) {
		panic("short UDP write")
	}
	check(rx.SetReadDeadline(time.Now().Add(3 * time.Second)))
	var data, oob [128]byte
	n, nctl, flags, _, err := rx.ReadMsgUDP(data[:], oob[:])
	check(err)
	if flags&(syscall.MSG_TRUNC|syscall.MSG_CTRUNC) != 0 || !bytes.Equal(data[:n], payload) {
		panic("unexpected or truncated UDP datagram")
	}
	msgs, err := syscall.ParseSocketControlMessage(oob[:nctl])
	check(err)
	got := -1
	for _, msg := range msgs {
		if int(msg.Header.Level) == f.level && int(msg.Header.Type) == f.cmsg {
			if got != -1 || len(msg.Data) != 4 {
				panic("ambiguous ancillary value")
			}
			got = int(binary.LittleEndian.Uint32(msg.Data))
		}
	}
	fmt.Printf("TTL-HL-RECV %s %s sent=%d got=%d want=%d\n", f.network, phase, f.original, got, want)
	if got != want {
		panic("wrong received hop count")
	}
}

func (f family) probe(control bool) {
	addr := &net.UDPAddr{IP: net.ParseIP(f.addr)}
	rx, err := net.ListenUDP(f.network, addr)
	check(err)
	defer rx.Close()
	tx, err := net.DialUDP(f.network, nil, rx.LocalAddr().(*net.UDPAddr))
	check(err)
	defer tx.Close()
	socketOption(rx, f.level, f.recvOpt, 1)
	socketOption(tx, f.level, f.sendOpt, f.original)
	f.sample(rx, tx, "before", f.original)
	// Require a functioning legacy mangle table, even in the negative control.
	check(command("/usr/sbin/"+f.tool, "-t", "mangle", "-S", "OUTPUT"))
	errno := f.revision()
	err = f.rule("-A")
	fmt.Printf("TTL-HL-RULE %s revision_errno=%d installed=%t\n", f.network, errno, err == nil)
	if control {
		if errno != syscall.ENOENT || err == nil {
			panic("expected absent target and rejected rule")
		}
		f.sample(rx, tx, "rejected", f.original)
		return
	}
	if errno != 0 {
		panic(errno)
	}
	check(err)
	f.sample(rx, tx, "active", f.rewritten)
	check(f.rule("-D"))
	f.sample(rx, tx, "removed", f.original)
}

func main() {
	if os.Getpid() != 1 {
		panic("guest PID 1 only")
	}
	defer func() {
		if err := recover(); err != nil {
			fmt.Println("TTL-HL-FAIL", err)
		}
		_ = syscall.Reboot(syscall.LINUX_REBOOT_CMD_POWER_OFF)
	}()
	check(syscall.Mount("proc", "/proc", "proc", 0, ""))
	cmdline, err := os.ReadFile("/proc/cmdline")
	check(err)
	mode := ""
	for _, arg := range strings.Fields(string(cmdline)) {
		if strings.HasPrefix(arg, "ttl_hl_test=") {
			mode = strings.TrimPrefix(arg, "ttl_hl_test=")
		}
	}
	if mode != "control" && mode != "candidate" {
		panic("missing guest test mode")
	}
	check(command("/bin/busybox", "ip", "link", "set", "lo", "up"))
	for _, f := range families {
		f.probe(mode == "control")
	}
	fmt.Printf("OP13-TTL-HL-%s-PASSED\n", strings.ToUpper(mode))
}
