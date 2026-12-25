#!/bin/bash
# Download what build/build.py and tools/emulator need into work/ (work/ is not committed):
#   work/tools/usr/bin/{unsquashfs,mksquashfs,ubinize,qemu-arm-static}  from Arch Linux packages
#   work/venv/                                                          Python venv with ubi_reader
# Run once, from anywhere. Needs bash, python3 with venv and pip, and a tar that reads .tar.zst.
# The binaries are for x86_64 Linux and need these system libraries: liblz4, liblzma, liblzo2, libz, libzstd.
# ARCH_MIRROR overrides the package mirror.
set -euo pipefail
root=$(cd "$(dirname "$(realpath "$0")")/.." && pwd)
tools=$root/work/tools
mirror=${ARCH_MIRROR:-https://geo.mirror.pkgbuild.com}
mkdir -p "$tools"

fetch() {   # fetch <arch package>: unpack the newest x86_64 build of the package into work/tools
	python3 - "$1" "$mirror" "$tools/$1.pkg" <<'PY'
import json, sys, urllib.request
name, mirror, dest = sys.argv[1:4]
req = urllib.request.Request(f'https://archlinux.org/packages/search/json/?name={name}',
                            headers={'User-Agent': 'rd15-firmware-patcher'})
with urllib.request.urlopen(req, timeout=60) as r:
    results = json.load(r)['results']
if not results:
    sys.exit(f'{name}: not found on archlinux.org')
url = f"{mirror}/{results[0]['repo']}/os/x86_64/{results[0]['filename']}"
print(url)
urllib.request.urlretrieve(url, dest)
PY
	tar -C "$tools" -xf "$tools/$1.pkg"
	rm -f "$tools/$1.pkg" "$tools/.BUILDINFO" "$tools/.MTREE" "$tools/.PKGINFO"
}

for pkg in squashfs-tools mtd-utils qemu-user-static; do
	fetch "$pkg"
done

python3 -m venv "$root/work/venv"
"$root/work/venv/bin/pip" install --quiet 'ubi_reader==0.8.16'

bins="$tools/usr/bin"
missing=$(for b in unsquashfs mksquashfs ubinize qemu-arm-static; do ldd "$bins/$b"; done 2>&1 \
	| grep -o 'lib[^ ]* => not found' | sort -u || true)
if [ -n "$missing" ]; then
	echo "These libraries are missing on this computer. Install them and run this script again:" >&2
	echo "$missing" >&2
	exit 1
fi
"$bins/mksquashfs" -version 2>&1 | head -1 || true
"$bins/ubinize" --version 2>&1 | head -1 || true
"$bins/qemu-arm-static" --version | head -1 || true
"$root/work/venv/bin/pip" show ubi_reader | grep -E '^(Name|Version)'
echo "done: $root/work"
