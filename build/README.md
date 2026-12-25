# Custom firmware for the Xiaomi BE3600 2.5G (RD15)

Turns a stock Xiaomi release into a `root.ubi` with an English web UI, no cloud or
statistics services, no automatic updates, SSH on every boot and optional DNS over HTTPS.
The Mi WiFi and Mi Home apps cannot control the router in this build.

## Guides

Step-by-step guides are in `docs/`: [install](../docs/install.md),
[rollback and recovery](../docs/rollback.md),
[opening SSH on stock firmware with xmir-patcher](../docs/xmir-patcher.md) and
[screenshots of every page](../docs/screenshots.md).

## Build

    build/build.py <stock firmware.bin>

It verifies Xiaomi's signature on the file and writes `out/<version>/root.ubi` and `SHA256SUMS`.
Stock 1.0.111 and 1.0.87 are known to build.

## Updating to a new version

1. `build/check-update.py` reports whether a newer RD15 release exists and links to it.
2. Download the `.bin`, then run `build/build.py <file.bin>`. It checks Xiaomi's signature
   and writes `out/<version>/root.ubi`.
3. The build stops, without writing an image, when it finds something it does not know:
   - **Untranslated text:** add the strings listed in `out/<version>/untranslated.json`
     to `build/en.json` (`"Chinese": "English"`) and rerun.
   - **Unreviewed entries** (new services, cron lines, hooks, programs or Xiaomi hosts):
     check that none is a new tracker or updater, add a deletion to `build.py` if one is,
     then rerun with `--accept-baseline`.
   - **A patch that no longer matches:** adapt that patch in `build.py`. Do not loosen its check.
   - **A failed signature:** the file is not an unmodified Xiaomi release. Do not use it.
4. `build/flash.sh out/<version>/root.ubi [host]`. The host defaults to `192.168.31.1`, the
   address of this firmware and of stock firmware. It asks before writing.

The web UI's manual upload accepts only signed Xiaomi files, so it can restore an official
ROM but cannot install `root.ubi`.

## Flashing and rollback

The router has two system slots. `flash.sh` always writes the inactive one and then switches to it,
so each flash replaces the older of the two systems. The previous one stays available:

    nvram set flag_boot_rootfs=<old slot>; nvram set flag_last_success=<old slot>; nvram commit; reboot

The settings of stock and custom firmware are shared by both slots and survive updates.

## SSH

    ssh -o HostKeyAlgorithms=ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa root@192.168.31.1

After a factory reset the password is `root`; an existing password is kept. Change it with `passwd`.
Telnet also listens, as in stock firmware, with the same password. The firewall blocks both from
the Internet side; they are open to everyone on the local network.

## DNS over HTTPS

Off by default. Turn it on and choose the resolver at **Advanced settings > DNS over HTTPS**.
There is no fallback to plain DNS: if the resolver cannot be reached, lookups fail until it
recovers or the setting changes. To turn it off from SSH:

    uci set doh.main.enabled=0; uci commit doh; /etc/init.d/doh restart

## Requirements

Python 3 with `venv` and `pip`, `openssl`, ImageMagick 7 (`magick`) with DejaVu Sans, and a `tar` that
reads `.tar.zst`. Run `tools/setup-work.sh` once: it downloads squashfs-tools, mtd-utils and
qemu-user-static into `work/tools` and installs ubi_reader into `work/venv`. The main `README.md`
lists the system libraries they need.
