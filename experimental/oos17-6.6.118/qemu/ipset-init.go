// Probe the stock legacy ipset API and a counting-only xt_set rule in a NIC-less guest.
package main

import (
	"bytes"
	"fmt"
	"net"
	"os"
	"os/exec"
	"strconv"
	"strings"
	"syscall"
	"time"
	"unsafe"
)

const ipset = "/usr/sbin/ipset"

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func run(tool string, args ...string) string {
	out, err := exec.Command(tool, args...).CombinedOutput()
	if err != nil {
		panic(fmt.Sprintf("%s %v: %v: %s", tool, args, err, out))
	}
	return string(out)
}

// SO_IP_SET and struct ip_set_req_version from linux/netfilter/ipset/ip_set.h.
func version() (uint32, syscall.Errno) {
	fd, err := syscall.Socket(syscall.AF_INET, syscall.SOCK_RAW, syscall.IPPROTO_RAW)
	check(err)
	defer syscall.Close(fd)
	msg := [2]uint32{0x100, 0}
	size := uint32(8)
	_, _, errno := syscall.Syscall6(syscall.SYS_GETSOCKOPT, uintptr(fd), syscall.IPPROTO_IP,
		83, uintptr(unsafe.Pointer(&msg[0])), uintptr(unsafe.Pointer(&size)), 0)
	return msg[1], errno
}

func testMember(name, addr string, want bool) {
	out, err := exec.Command(ipset, "test", name, addr).CombinedOutput()
	if want {
		check(err)
	} else if e, ok := err.(*exec.ExitError); !ok || e.ExitCode() != 1 || !strings.Contains(string(out), "is NOT in set") {
		panic(fmt.Sprintf("expected non-member, got: %v %s", err, out))
	}
}

func probeTypes() {
	types := strings.Fields("bitmap:ip bitmap:ip,mac bitmap:port hash:ip hash:ip,mark hash:ip,port hash:ip,port,ip hash:ip,port,net hash:ip,mac hash:mac hash:net,port,net hash:net hash:net,net hash:net,port hash:net,iface list:set")
	for _, kind := range types {
		args := []string{"create", "op13_type", kind}
		switch kind {
		case "bitmap:ip", "bitmap:ip,mac":
			args = append(args, "range", "127.0.0.1-127.0.0.4")
		case "bitmap:port":
			args = append(args, "range", "4000-4003")
		}
		run(ipset, args...)
		run(ipset, "destroy", "op13_type")
		fmt.Println("IPSET-TYPE created/destroyed", kind)
	}
}

func count(tool, name string) int {
	// Exact counters; the test rule has no target and therefore does not
	// change the verdict. The increment must follow membership, not delivery.
	text := run(tool, "-n", "-v", "-x", "-L", "OUTPUT")
	result := -1
	for _, line := range strings.Split(text, "\n") {
		if strings.Contains(line, "match-set "+name+" dst") {
			if result != -1 {
				panic("duplicate counting rule")
			}
			var err error
			result, err = strconv.Atoi(strings.Fields(line)[0])
			check(err)
		}
	}
	if result < 0 {
		panic("counting rule missing: " + text)
	}
	return result
}

func flow(network, family, addr, other, tool string) {
	name := "op13_" + family
	run(ipset, "create", name, "hash:ip", "family", family)
	run(ipset, "add", name, other)
	testMember(name, other, true)
	rx, err := net.ListenUDP(network, &net.UDPAddr{IP: net.ParseIP(addr)})
	check(err)
	defer rx.Close()
	dest := rx.LocalAddr().(*net.UDPAddr)
	tx, err := net.DialUDP(network, nil, dest)
	check(err)
	defer tx.Close()
	spec := []string{"OUTPUT", "-o", "lo", "-p", "udp", "--dport", strconv.Itoa(dest.Port),
		"-m", "set", "--match-set", name, "dst"}
	run(tool, append([]string{"-A"}, spec...)...)
	for i, phase := range []string{"before", "member", "removed"} {
		if i == 1 {
			run(ipset, "add", name, addr)
		} else if i == 2 {
			run(ipset, "del", name, addr)
		}
		testMember(name, addr, i == 1)
		testMember(name, other, true)
		payload := []byte(network + ":" + phase)
		n, err := tx.Write(payload)
		check(err)
		if n != len(payload) {
			panic("short send")
		}
		check(rx.SetReadDeadline(time.Now().Add(3 * time.Second)))
		var buf [64]byte
		n, err = rx.Read(buf[:])
		check(err)
		if !bytes.Equal(buf[:n], payload) {
			panic("unexpected datagram")
		}
		counter := count(tool, name)
		fmt.Printf("IPSET-UDP %s %s received=true rule_packets=%d\n", network, phase, counter)
		if counter != []int{0, 1, 1}[i] {
			panic("counter did not follow membership")
		}
	}
	run(tool, append([]string{"-D"}, spec...)...)
	run(ipset, "destroy", name)
}

func main() {
	if os.Getpid() != 1 {
		panic("guest PID 1 only")
	}
	defer func() {
		if err := recover(); err != nil {
			fmt.Println("IPSET-FAIL", err)
		}
		_ = syscall.Reboot(syscall.LINUX_REBOOT_CMD_POWER_OFF)
	}()
	check(syscall.Mount("proc", "/proc", "proc", 0, ""))
	cmd, err := os.ReadFile("/proc/cmdline")
	check(err)
	mode := ""
	for _, arg := range strings.Fields(string(cmd)) {
		if strings.HasPrefix(arg, "ipset_test=") {
			mode = strings.TrimPrefix(arg, "ipset_test=")
		}
	}
	v, errno := version()
	fmt.Printf("IPSET-PROTOCOL version=%d errno=%d\n", v, errno)
	switch mode {
	case "control":
		if errno != syscall.ENOPROTOOPT {
			panic("unexpected protocol result on r2")
		}
		out, err := exec.Command(ipset, "create", "op13_absent", "hash:ip").CombinedOutput()
		if e, ok := err.(*exec.ExitError); !ok || e.ExitCode() <= 0 {
			panic(fmt.Sprintf("expected rejected ipset create: %v %s", err, out))
		}
		fmt.Printf("IPSET-CONTROL create rejected: %s", out)
	case "candidate":
		if errno != 0 || v != 7 {
			panic("ipset protocol 7 unavailable")
		}
		run("/bin/busybox", "ip", "link", "set", "lo", "up")
		probeTypes()
		flow("udp4", "inet", "127.0.0.1", "127.0.0.2", "/usr/sbin/iptables-legacy")
		flow("udp6", "inet6", "::1", "2001:db8::2", "/usr/sbin/ip6tables-legacy")
	default:
		panic("invalid guest mode")
	}
	fmt.Printf("OP13-IPSET-%s-PASSED\n", strings.ToUpper(mode))
}
