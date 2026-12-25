#!/bin/bash
# Write a built root.ubi to the inactive system slot of an RD15 and boot it.
#   flash.sh <root.ubi> [host]      host defaults to 192.168.31.1
set -eu

die() { echo "ABORT: $*" >&2; exit 1; }

[ $# -ge 1 ] && [ $# -le 2 ] || { echo "usage: $0 <root.ubi> [host]" >&2; exit 2; }
image=$1
host=${2:-192.168.31.1}
[ -f "$image" ] || die "$image not found"
dir=$(cd "$(dirname "$image")" && pwd)
name=$(basename "$image")
[ -f "$dir/SHA256SUMS" ] || die "$dir/SHA256SUMS not found"
want=$(awk -v n="$name" '$2 == n { print $1 }' "$dir/SHA256SUMS")
have=$(sha256sum "$dir/$name" | cut -d' ' -f1)
[ -n "$want" ] && [ "$want" = "$have" ] || die "$name does not match SHA256SUMS"

# The stock dropbear only accepts exactly this host key algorithm list.
opts=()
[ "$host" = 192.168.31.1 ] && opts=(-o HostKeyAlgorithms=ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa)
ctl=$(mktemp -d)
opts+=(-o ControlMaster=auto -o "ControlPath=$ctl/s" -o ControlPersist=600)
trap 'ssh "${opts[@]}" -O exit "root@$host" 2>/dev/null || true; rm -rf "$ctl"' EXIT
remote() { ssh "${opts[@]}" "root@$host" "$@"; }

# Read-only checks. Prints: <current slot> <target slot> <target mtd number>
info=$(remote '
fail() { echo "$*" >&2; exit 1; }
[ "$(cat /proc/xiaoqiang/model)" = RD15 ] || fail "model is not RD15"
cur=$(nvram get flag_boot_rootfs)
case "$cur" in
	0) target=1; part=rootfs_1 ;;
	1) target=0; part=rootfs ;;
	*) fail "flag_boot_rootfs is \"$cur\", expected 0 or 1" ;;
esac
line=$(grep "\"$part\"\$" /proc/mtd)
[ "$(echo "$line" | grep -c .)" = 1 ] || fail "partition $part not found"
set -- $line
num=${1%:}; num=${num#mtd}
[ "$2" = 02a00000 ] || fail "partition $part has size $2, expected 02a00000"
run=$(cat /sys/class/ubi/ubi0/mtd_num) || fail "running system not found"
[ "$num" != "$run" ] || fail "mtd$num holds the running system"
free=$(df -k /tmp | awk "NR > 1 { f = \$(NF - 2) } END { print f }")
[ "$free" -ge 40960 ] || fail "/tmp has only $free kB free, need 40960"
which ubiformat >/dev/null || fail "ubiformat missing"
echo "$cur $target $num"
') || die "router check failed"
read -r cur target num <<<"$info"
[[ "$cur$target" =~ ^(01|10)$ && "$num" =~ ^[0-9]+$ ]] || die "unexpected router reply: $info"

cat <<EOF
Router:  $host, running from slot $cur
Target:  slot $target, /dev/mtd$num
Image:   $dir/$name

The system in slot $target WILL BE OVERWRITTEN. The running one stays as fallback.
Slots alternate: each flash replaces the system that is not running.
EOF
read -rp 'Type FLASH to continue: ' answer
[ "$answer" = FLASH ] || die "cancelled, nothing was changed"

scp -O "${opts[@]}" "$dir/$name" "root@$host:/tmp/root.ubi" || die "copy failed, nothing was changed"
sum=$(remote 'sha256sum /tmp/root.ubi') || die "cannot read the copied image, nothing was changed"
[ "${sum%% *}" = "$have" ] || die "the copied image is damaged, nothing was changed"

remote "ubiformat /dev/mtd$num -f /tmp/root.ubi -s 2048 -O 2048 -y" ||
	die "ubiformat failed. Slot $target is not bootable; boot flags are unchanged, the router keeps using slot $cur."

remote "nvram set flag_boot_rootfs=$target && nvram set flag_last_success=$target && nvram commit" ||
	die "could not switch slots. Check 'nvram get flag_boot_rootfs' before rebooting."
remote '(sleep 1; reboot) >/dev/null 2>&1 &' || true

cat <<EOF

Flashed. The router is rebooting into slot $target; allow about 3 minutes.
  Web:      http://192.168.31.1  (hard-refresh the browser: Ctrl+Shift+R)
  SSH:      ssh -o HostKeyAlgorithms=ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa root@192.168.31.1
            Password: the existing one, or "root" after a factory reset. Change it with: passwd
  Rollback: nvram set flag_boot_rootfs=$cur; nvram set flag_last_success=$cur; nvram commit; reboot
  If the router is unreachable: see "Recover when the router does not boot" in docs/rollback.md
EOF
