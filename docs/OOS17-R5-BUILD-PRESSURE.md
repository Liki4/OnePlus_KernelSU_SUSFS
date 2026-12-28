# R5 build pressure, 2026-12-04 (UTC)

The interrupted run produced no integrated candidate. Keep the r4 rollback
and gate fixtures. Do not resume the old multi-tree layout. This investigation
did not stress-test the machine, delete old runs or change host settings.

## What was observed

| View | Observation | Interpretation |
| --- | --- | --- |
| Earlier in the run | `/tmp` 9.4 GiB used, `/dev/shm` 4.4 GiB used; `MemAvailable` 2.26 GiB and swap in use 0.59 GiB | Intermediate trees were already competing for memory before the final build. |
| Around 06:36 | `/tmp` about 11 GiB and `/dev/shm` 5.9 GiB used. LXC reported `MemTotal` 16 GiB, `Shmem` 14.39 GiB, `MemAvailable` 731 MiB, swap in use 1.98 GiB and `Dirty` 0 KiB. | The two mounts do not provide independent pools of RAM. `df` counts allocated tmpfs storage, not just resident pages; do not add `Shmem` to those totals. One zero dirty-page sample does not rule out storage stalls. |
| Build timeline | An isolated `ld.lld --threads=1` ended with `Killed` at 06:28. The *separate* combined run was still compiling drivers at 06:50:47; it did not record `build.rc`. The new LXC boot began at about 06:54. | Neither a compiler diagnostic nor evidence that a specific OOM killer terminated the combined run. The old source, build output and kit under tmpfs did not survive. |
| Persistent storage after restart | `/dev/loop0` ext4: 98 GiB total, 525 MiB available to this user; `artifacts/` about 14 GiB, including 12 GiB `build-scratch/`. Three `.cache/liki4-202-*` control builds use another 5.9 GiB together. | Real disk consumption, not a measurement of write throughput or PSI. A prior r4-on build output alone was about 2 GiB; another normal full build does not fit here. Do not sum the nested 12 and 14 GiB. |
| No build, after restart | In an 8.00 s interval, LXC-root and session `io.pressure` some/full totals did not increase; root cgroup swap use, `pgscan` and `pgsteal` did not increase. The `/proc/pressure/io` view increased by about 0.035% some and 0.034% full over this interval. | This is an idle reference, **not** a measurement of the freeze. `/proc/pressure` is mounted through LXCFS; its rolling averages cannot identify the offending task or physical disk. |

There were multiple experimental source trees and build outputs, plus an r4
reference and compiler kit on tmpfs. Their growing footprint, the loss of
available memory and increased swap occupancy give a concrete mechanism:
tmpfs and compiler/linker allocations can force reclaim, refaults and swap
I/O. They do not establish the swap **rate**, the host device latency or the
cause of every freeze. PSI is time spent stalled, not disk bandwidth. There
is no synchronized host PSI/device trace or host OOM decision for this event.

## Measured rerun (same kernel features and full BTF)

The full build service exited successfully in 18 min 37 s, reporting 2.5 GiB
peak and zero swap. The 85 ten-second samples from **07:34:33 to 07:48:33**
covered the last 14 minutes, including linking, not the entire build. In
that window the maximum recorded build `memory.peak` was 2.56 GiB; LXC
`MemAvailable` never sampled below 11.28 GiB. Container swap use stayed zero;
container `pgscan` and `memory.pressure` totals did not advance. LXC cgroup
I/O full-stall time was **0.00022%** of the interval; the build unit alone
was **0.00009%**. These are interval fractions, not `avg10` readings. The
successful final QEMU gate service, run later, reported 491.5 MiB peak and
zero swap. No earlier artifacts were deleted to achieve these results.

## Containing and measuring the next attempt

- Keep one fresh checkout and one output; run only one compile/link or QEMU
  workload at a time. Prefer a persistent scratch volume with room for the
  checkout, tools, intermediates and verification; `/var/tmp` here is on the
  same nearly-full root volume. Do not treat unused tmpfs quota as free RAM.
- For this container, the low-pressure attempt uses a dedicated user service
  with `MemoryMax=8G`, `MemorySwapMax=0`, `CPUQuota=180%`, idle I/O priority,
  and two make workers. Apply the limit from the **first** source/tool write;
  wrapping just the linker misses tmpfs pages charged to an earlier writer.
  Verify the live `memory.max`, `memory.swap.max` and `cpu.max`. These caps do
  not limit unrelated services or guarantee zero host I/O stalls.
- The recovery used successive, non-overlapping services to resume failed
  tool restores. Earlier services' tmpfs files are still present but may no
  longer be charged to the active build unit: **monitor the container as
  well as the unit**. For a fresh run, use one unit across setup and build
  (or a single capped parent slice). The checked-in build script matches the tested two-worker copy; CPU quota alone does not limit the number of concurrent compilers.
- To check the applied settings without launching another build:

  ```sh
  unit=liki4-r5-bounded-s6.service
  cg=/sys/fs/cgroup$(systemctl --user show "$unit" -p ControlGroup --value)
  test "$cg" != /sys/fs/cgroup && test -r "$cg/io.pressure" || exit 1
  cat "$cg/memory.max" "$cg/memory.swap.max" "$cg/cpu.max"
  cat "$cg/io.pressure" "$cg/memory.pressure" "$cg/memory.events"
  ```
- Sample the build cgroup and LXC root at the same timestamps. Use differences
  in PSI `total` (microseconds) over elapsed monotonic time. Keep per-device
  `io.stat` separate: adding loop and backing-device byte counters may count
  the same traffic twice. Check `memory.events`, `shmem`, swap usage, scan
  and reclaim counters with build progress.
- If the problem recurs, compare the same UTC window on the **PVE host**:
  `/proc/pressure/{io,memory}`, `vmstat 1` (`si`/`so` after the first line),
  `iostat -xz 1` on the real backing device and kernel/OOM logs. Only the host
  can separate this guest's activity from another VM or a shared storage issue.

Local evidence: `artifacts/build-scratch/r5-rc1/combined/build.log`,
`artifacts/build-scratch/r5-scheduler/ogki-r37-attempt-01/guest-link-oom.log`
and the new `artifacts/build-scratch/r5-rc1/pressure-*.jsonl`. The latter is
**post-restart data only**. The earlier memory snapshots were recorded in the
original session, not reconstructed from current `/proc` counters.
