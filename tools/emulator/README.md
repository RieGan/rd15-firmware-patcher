# Emulator: run the built firmware on a PC

`ns.sh` runs the firmware's own ARM programs from an unpacked `root.ubi` on a PC, without a router. The screenshots in `docs/` were taken this way, and it is how the service and web UI checks of this project were run.

It does not emulate the router's hardware. It copies the rootfs into a private tmpfs, starts a chroot in a new network namespace, and runs the ARM binaries through `qemu-arm-static`, registered with binfmt_misc inside that namespace. A small replacement for `ubus` (`ubus` in this folder) answers procd's `service set/add/delete` calls by starting and stopping the real programs. `web.sh` starts the web server the way the firmware does and publishes it on the PC.

## Limits

- No Wi-Fi, no WAN, no LEDs: pages and values that need hardware are empty.
- procd is not running. Its restart and respawn behaviour is not exercised, and the DNS-over-HTTPS proxy's switch to user `nobody` cannot be checked: only the root user exists in the namespace, so the shim drops `-u` and `-g`.
- Programs run much slower than on the router.

## Requirements

- Linux with unprivileged user namespaces (`unshare -Umpfn`), run as a normal user.
- `pasta` from [passt](https://passt.top/), only for `web.sh`.
- `work/` from `tools/setup-work.sh`: it provides `qemu-arm-static`, `unsquashfs` and `ubireader_extract_images`.

## Use

Unpack an image. The examples use `out/1.0.111`; use your own version folder.

    W=$(mktemp -d)
    work/venv/bin/ubireader_extract_images -o $W/v out/1.0.111/root.ubi
    work/tools/usr/bin/unsquashfs -no-progress -no-exit-code -d $W/root $W/v/*/*rootfs*

Run a shell script inside the firmware:

    printf 'uname -m\ncat /etc/custom_rom_id\n' > $W/hello.sh
    tools/emulator/ns.sh $W/root $W/hello.sh

It prints the machine type and the build id, for example `rd15-1.0.111-111960a277b0`.

Start the web UI on http://127.0.0.1:18080:

    IP=$(ip -4 -o route get 192.0.2.1 | sed -E 's/.* src ([0-9.]+).*/\1/')     # the PC's address on the interface that has the default route
    PORTS=18080:80 tools/emulator/ns.sh $W/root tools/emulator/web.sh $IP

`web.sh` prints `READY` after about half a minute and then runs until you stop it with Ctrl+C. It writes one admin session, bound to the client address the web server sees: with `pasta` that is the PC's address on the interface that has the default route, the `IP` above. Another address, for example that of a second network interface, gives `Invalid token`. The session's token is 32 times the letter `b`:

    http://127.0.0.1:18080/cgi-bin/luci/;stok=bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb/web/prosetting/doh

When done, stop it and delete `$W`. Check that nothing is left: `pgrep -af 'qemu-arm-static|pasta'` prints nothing.

## Files

- `ns.sh <rootfs> <script> [args]`: sets up the namespace and chroot, copies the script in as `/tmp/t.sh` and runs it. `PORTS=18080:80` publishes port 80 of the namespace as 18080 on 127.0.0.1.
- `ubus`: the shim described above. It also adds `-d` to `dnsmasq` so that the process keeps its PID.
- `web.sh [PC address]`: starts `ubusd`, `dnsmasq`, the FastCGI processes and `nginx`, writes the session and waits.
