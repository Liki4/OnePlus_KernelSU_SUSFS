# SPDX-License-Identifier: GPL-2.0
# This adapter targets only ACK c4127a25dcf3 and its DEFINE_LSM interface.
obj-$(CONFIG_BBG) += bbg.o
bbg-y := baseband_guard.o blkdev_helper.o tracing/tracing.o
ccflags-y += -DBBG_USE_DEFINE_LSM -DBBG_COMPAT_SELINUX_CRED -DBB_HAS_SELINUX_STATE -DBB_HAS_IOCTL_COMPAT
ccflags-y += -DBBG_VERSION=\"48d9fdea\" -DBBG_REPO=\"vc-teahouse/Baseband-guard\"
ccflags-y += -I$(srctree)/block -I$(srctree)/security/selinux -I$(srctree)/security/selinux/include -I$(obj)

# Keep generated headers local: do not race security/selinux's own genheaders.
$(addprefix $(obj)/,$(bbg-y)): $(obj)/flask.h
quiet_cmd_bbg_genhdrs = GEN     $(obj)/flask.h
      cmd_bbg_genhdrs = $< $(obj)/flask.h $(obj)/av_permissions.h
targets += flask.h
clean-files += av_permissions.h
$(obj)/flask.h: scripts/selinux/genheaders/genheaders FORCE
	$(call if_changed,bbg_genhdrs)
