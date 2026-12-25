#!/bin/bash
# ns.sh <rootfs> <script> [args]: run <script> in an ARM chroot of a private tmpfs copy of <rootfs>,
# in its own network namespace. PORTS=18080:80 publishes the web UI on 127.0.0.1:18080.
export T=$(dirname "$(realpath "$0")")
export P=$(dirname "$(dirname "$T")")   # repository root; this script lives in tools/emulator/
export R=$(realpath "$1") S=$(realpath "$2"); shift 2; export A="$*"
unshare -Umpfn --map-root-user bash -c '
mount --make-rprivate /; mount -t tmpfs -o size=400m,mode=755 none /mnt; mkdir /mnt/bf /mnt/r
until ls /sys/class/net | grep -qv "^lo$"; do sleep 0.1; n=$((n+1)); [ $n -gt 60 ] && exit 8; done
cp -r --preserve=mode,links,timestamps $R/. /mnt/r/
mount -t binfmt_misc none /mnt/bf || exit 9
Q=$P/work/tools/usr/bin/qemu-arm-static
for x in "a \x02" "b \x03"; do set -- $x
printf ":$1:M::\x7fELF\x01\x01\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00$2\x00\x28\x00:\xff\xff\xff\xff\xff\xff\xff\x00\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff:$Q:F" > /mnt/bf/register; done
mount --rbind /dev /mnt/r/dev; mount -t proc proc /mnt/r/proc; mount -t tmpfs none /mnt/r/tmp
mkdir -p /mnt/r/tmp/{lock,run,etc,state,lib}
mv /mnt/r/bin/ubus /mnt/r/bin/ubus.real; install -m755 $T/ubus /mnt/r/bin/ubus
cp $S /mnt/r/tmp/t.sh; exec chroot /mnt/r /bin/sh /tmp/t.sh $A' &
U=$!; sleep 0.4
pasta --config-net -q -f -t ${PORTS:-none} -u none -T none -U none $(pgrep -P $U | head -1) &
wait $U
