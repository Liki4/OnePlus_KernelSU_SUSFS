# OnePlus 13 `.202 r3-rc1`：从 r2 测试和回退（Mac）

本文对应 r3-rc1 的单独命名 tagfix1 维护构建；以包内 `SHA256SUMS` 为准。
r2-rc1 保留作回退，其说明见 [r2 指南](OOS17-R2-RC1-FLASH.md)。

> **tagfix1 说明：** 原 r3-rc1 在 Manager 中报告 `v0.0.1(33355)`；tagfix1 应报告
> `v3.4.2(33355)`。功能配置仍使用 `ksun-susfs-r3-rc1`，这是单独命名的维护构建，
> 没有新增功能声明。早期 rc1 示例文件名不能混用：本指南中的包名必须使用对应的
> `r3-rc1-tagfix1` 文件以及新目录内的 `SHA256SUMS`。

仅适用于**已解锁、正在运行 `CPH2653_17.0.1.202(EX01)` 的 OnePlus 13 GLO**。
这是一个整合内核，不是三个增量包。AK3 ZIP 和独立 `boot.img` **二选一**；
不写 `init_boot`、`vendor_boot`、`vbmeta` 或另一个槽，不清除数据、不重新上锁。
升级同一个 `.202` 时，**不要默认选非活动槽**：那里可能还是 `.600`。

## 先在 Mac 准备

1. 把 r3 的 ZIP、`_boot.img`、`SHA256SUMS`、`check-r3-readback.py` 和
   `adb-baseline.sh` 放在同一目录。在该目录运行 `shasum -a 256 -c SHA256SUMS`，
   确认 ZIP、IMG **两项都为 OK**。先确认 Mac 有 ADB、fastboot；走 AK3 路径还需要 Python 3。
2. **单独**留好 r2-rc1 的独立 `boot.img`。`shasum -a 256 <实际的r2镜像文件名>` 应为
   `0efb323b4557105241e15404fc103271658533ef58eefcaaca2a6552eda3f786`。
   已发布的 [r1](https://github.com/Liki4/OnePlus_KernelSU_SUSFS/releases/tag/oos17-17.0.1.202-r1)
   也可作 root 回退。匹配的原厂 `.202` boot 只能作为无内核 root 的备选，不要用 `.600` 的 boot。
3. 存好重要数据。在当前 Android 里运行并**记录**：

   ```sh
   adb shell getprop ro.product.model
   adb shell getprop ro.build.display.id
   adb shell getprop ro.boot.slot_suffix
   ```

   前两项须分别是 `CPH2653`、`CPH2653_17.0.1.202(EX01)`。把 `_a` / `_b`
   记作 `a` / `b`。确认 bootloader 中 `fastboot devices` 只显示这台手机，
   `fastboot getvar current-slot` 与记录一致。不一致或无法辨认就停止，不写分区。

## 测试：只选一种

- **临时试启动（可选，优先尝试）：** 在 bootloader 中运行
  `fastboot boot Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r3-rc1-tagfix1_boot.img`。
  此机是否支持该命令未经验证。它**不安装**；如果报告不支持，或临时启动失败，
  不要继续自动刷写，回 bootloader 正常启动原来的 `.202` 槽即可。
- **AK3 持久安装：** 在现有已 root 的 `.202` 系统中，把 r3 ZIP 提供给 Kernel
  Flasher。**明确选择上面记录的 `.202` 槽**，安装完成后先不要重启。读回你选的
  boot 分区，在 Mac 新目录/新文件中保存。以下按**已确认是 `a`** 举例；是 `b`
  则将 `boot_a` 改为 `boot_b`。若当前就是临时启动的 r3，请先正常重启回原系统再操作。

   ```sh
   adb exec-out 'su -c "cat /dev/block/by-name/boot_a"' > r3-readback.img
   python3 check-r3-readback.py Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r3-rc1-tagfix1.zip r3-readback.img
   ```

   必须看到 `Verified .202 r3-rc1 kernel payload.`。AK3 重打包后的**整分区**
   哈希不一定等于独立 IMG；检查的是完整分区长度、boot v4 头和实际内核字节。
   安装或读回失败时不要尝试启动新安装；若可能已写入，走下面的持久安装回退。
- **独立 IMG 持久安装：** 进入 bootloader，重新执行 `fastboot getvar current-slot`。
  **仅在记录和当前结果都为 `a`** 时，可使用
  `fastboot flash boot_a Liki4Kernel_OP13_A17_202_android15-6.6.118_KSUN_33355_SuSFS_v2.4.0_r3-rc1-tagfix1_boot.img`；
  两者都为 `b` 则改为 `boot_b`。核对 fastboot 的写入成功结果后再
  `fastboot reboot`。失败不要尝试另一个槽。

## 首次开机与回退

- 在 Mac 的 r3 目录运行：

   ```sh
   adb shell -T 'su -c sh' < ./adb-baseline.sh > oos17-r3-tagfix1-report.txt
   ```

   确认报告有 `uid=0`、`selinux=Enforcing` 和末尾 `OP13-BASELINE-DONE`。
   Android 采集只使用上面这一条命令。tagfix1 的 Manager 应报告 `v3.4.2(33355)`；
   `kernel.config` 单独不能区分 rc1 与 tagfix1，因为二者 uname/config 相同。
   将报告中的 `kernel_notes_sha256` 与 `BUILD-SHA256SUMS` 中 `kernel.notes`
   的哈希比较。反馈报告以及 Manager 版本、SUSFS 2.4.0、root 授权隔离、Wi-Fi、
   移动数据、蓝牙和存储情况。只读报告**不能**证明 Android 应用权限、队列处理、
   包头改写或热点 NAT；请不要为采集而改防火墙或队列。
- **仅临时启动过：** 回 bootloader，检查 `current-slot`；若已变更，只选回先前记录且
   未写入的 `.202` 槽（例如记录是 `a` 时 `fastboot set_active a`）。复查后正常重启。
   不需要为了退出临时测试而刷回任何镜像。
- **持久安装后无 root 或无法启动：** 能进 Android 就 `adb reboot bootloader`，
  否则用设备按键进入 bootloader。核对 `fastboot devices` 和 `fastboot getvar current-slot`。
  **恢复的是最初记录的 `.202` 槽，不一定是失败后显示的当前槽**。例如记录为 `a`，
  把已校验的 r2 IMG 用 `fastboot flash boot_a <实际的r2镜像文件名>` 写回；若记录为 `b`，
  用 `boot_b`。写入成功后，如槽位已切换，显式 `fastboot set_active a` 或
  `fastboot set_active b` 选回刚恢复的槽。再次确认 `current-slot` 后才 `fastboot reboot`。
  不确定 `.202` 所在槽时停止，不覆盖仍可启动的另一套系统。
