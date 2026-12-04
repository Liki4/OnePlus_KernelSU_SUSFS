// Test IPv6 MASQUERADE on routed UDP between two guest network namespaces.
package main

import (
	"bufio"
	"fmt"
	"io"
	"net"
	"os"
	"os/exec"
	"strconv"
	"strings"
	"syscall"
	"time"
)

const (
	client = "2001:db8:1::2"
	inner  = "2001:db8:1::1"
	outer  = "2001:db8:2::1"
	server = "2001:db8:2::2"
	port   = 4077
	ip6t   = "/usr/sbin/ip6tables-legacy"
)

func check(err error) {
	if err != nil {
		panic(err)
	}
}

func run(cmd string, args ...string) string {
	out, err := exec.Command(cmd, args...).CombinedOutput()
	if err != nil {
		panic(fmt.Sprintf("%s %v: %v: %s", cmd, args, err, out))
	}
	return string(out)
}

func ip(args ...string) { run("/sbin/ip", args...) }

func endpoint(addr string, p int) *net.UDPAddr {
	return &net.UDPAddr{IP: net.ParseIP(addr), Port: p}
}

func read(conn *net.UDPConn, want string) *net.UDPAddr {
	check(conn.SetReadDeadline(time.Now().Add(5 * time.Second)))
	var data [128]byte
	n, peer, err := conn.ReadFromUDP(data[:])
	check(err)
	if string(data[:n]) != want {
		panic(fmt.Sprintf("expected %q, received %q", want, data[:n]))
	}
	return peer
}

func serve(phase, want string) {
	rx, err := net.ListenUDP("udp6", endpoint(server, port))
	check(err)
	defer rx.Close()
	fmt.Println("READY")
	peer := read(rx, phase)
	if !peer.IP.Equal(net.ParseIP(want)) {
		panic(fmt.Sprintf("receiver expected %s; observed %s", want, peer))
	}
	_, err = rx.WriteToUDP([]byte("reply:"+phase), peer)
	check(err)
	fmt.Printf("NAT6-PEER phase=%s saw=%s replied_to=%s\n", phase, peer.IP, peer)
}

func send(phase string, srcPort int) {
	tx, err := net.DialUDP("udp6", endpoint(client, srcPort), endpoint(server, port))
	check(err)
	defer tx.Close()
	_, err = tx.Write([]byte(phase))
	check(err)
	from := read(tx, "reply:"+phase)
	if !from.IP.Equal(net.ParseIP(server)) || from.Port != port {
		panic("reply from unexpected endpoint: " + from.String())
	}
	fmt.Printf("NAT6-REPLY phase=%s received_on=%s from=%s\n", phase, tx.LocalAddr(), from)
}

func flow(phase, want string, srcPort int) {
	// A fresh source port per phase avoids reusing a conntrack NAT mapping
	// after changing the rule. Both helper processes inherit PID 1's mount tree.
	listener := exec.Command("/sbin/ip", "netns", "exec", "wan", "/init", "serve", phase, want)
	listener.Stderr = os.Stderr
	pipe, err := listener.StdoutPipe()
	check(err)
	check(listener.Start())
	reader := bufio.NewReader(pipe)
	ready, err := reader.ReadString('\n')
	check(err)
	if ready != "READY\n" {
		panic("listener did not bind")
	}
	fmt.Print(run("/sbin/ip", "netns", "exec", "lan", "/init", "send", phase, strconv.Itoa(srcPort)))
	_, err = io.Copy(os.Stdout, reader)
	check(err)
	check(listener.Wait())
}

func link(ns, routerIf, peerIf, gateway, addr, remote string) {
	ip("netns", "add", ns)
	ip("link", "add", routerIf, "type", "veth", "peer", "name", peerIf)
	ip("link", "set", peerIf, "netns", ns)
	ip("link", "set", routerIf, "up")
	ip("-6", "addr", "add", gateway+"/64", "dev", routerIf, "nodad")
	ip("-n", ns, "link", "set", "lo", "up")
	ip("-n", ns, "link", "set", peerIf, "up")
	ip("-n", ns, "-6", "addr", "add", addr+"/64", "dev", peerIf, "nodad")
	ip("-n", ns, "-6", "route", "add", remote+"/64", "via", gateway, "dev", peerIf)
}

func main() {
	if os.Getpid() != 1 {
		// Helpers only exchange UDP; all network configuration is PID 1 only.
		if len(os.Args) != 4 {
			panic("expected guest helper args")
		}
		switch os.Args[1] {
		case "serve":
			serve(os.Args[2], os.Args[3])
		case "send":
			p, err := strconv.Atoi(os.Args[3])
			check(err)
			send(os.Args[2], p)
		default:
			panic("unknown guest helper")
		}
		return
	}
	defer func() {
		if err := recover(); err != nil {
			fmt.Println("NAT6-FAIL", err)
		}
		_ = syscall.Reboot(syscall.LINUX_REBOOT_CMD_POWER_OFF)
	}()
	check(syscall.Mount("proc", "/proc", "proc", 0, ""))
	check(syscall.Mount("sysfs", "/sys", "sysfs", 0, ""))
	cmd, err := os.ReadFile("/proc/cmdline")
	check(err)
	mode := ""
	for _, field := range strings.Fields(string(cmd)) {
		if strings.HasPrefix(field, "nat6_test=") {
			mode = strings.TrimPrefix(field, "nat6_test=")
		}
	}
	if mode != "candidate" && mode != "control" {
		panic("unknown test mode")
	}
	link("lan", "inside", "client0", inner, client, "2001:db8:2::")
	link("wan", "outside", "server0", outer, server, "2001:db8:1::")
	check(os.WriteFile("/proc/sys/net/ipv6/conf/all/forwarding", []byte("1\n"), 0600))
	flow("before", client, 41001)
	spec := []string{"POSTROUTING", "-o", "outside", "-s", client + "/128", "-d", server + "/128",
		"-p", "udp", "--dport", strconv.Itoa(port), "-j", "MASQUERADE"}
	insert := append([]string{"-t", "nat", "-A"}, spec...)
	if mode == "control" {
		tables, err := os.ReadFile("/proc/net/ip6_tables_names")
		check(err)
		for _, name := range strings.Fields(string(tables)) {
			if name == "nat" {
				panic("unexpected IPv6 NAT table")
			}
		}
		out, err := exec.Command(ip6t, insert...).CombinedOutput()
		if e, ok := err.(*exec.ExitError); !ok || e.ExitCode() <= 0 || !strings.Contains(string(out), "table `nat'") {
			panic(fmt.Sprintf("expected missing nat table: %v %s", err, out))
		}
		fmt.Println("NAT6-RULE absent; MASQUERADE rejected")
		flow("rejected", client, 41002)
	} else {
		run(ip6t, insert...)
		flow("active", outer, 41002)
		run(ip6t, append([]string{"-t", "nat", "-D"}, spec...)...)
		flow("removed", client, 41003)
	}
	fmt.Printf("OP13-NAT6-%s-PASSED\n", strings.ToUpper(mode))
}
