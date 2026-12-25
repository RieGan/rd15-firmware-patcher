# rd15-firmware-patcher

Custom firmware for the **Xiaomi Router BE3600 2.5G (model RD15)**, built on your own PC from a stock MiWiFi release.

`build/build.py` checks Xiaomi's signature on a stock ROM, patches it, and writes a flashable `root.ubi` with:

- an English web UI,
- no cloud or statistics services, and no automatic updates,
- SSH on every boot,
- DNS over HTTPS with its own settings page, off by default,
- no control by the Mi WiFi and Mi Home apps.

> [!IMPORTANT]
> The image has been flashed on one real router so far (1.0.111, 26 December 2026), from another third-party firmware; flashing from stock firmware is untested. It booted, and Wi-Fi, the web UI, SSH and a PPPoE connection worked. DNS over HTTPS was tested only on a PC in an ARM emulator. Read [Install](docs/install.md) and [Rollback and recovery](docs/rollback.md) first.
> Flashing can render a router unusable. The way back is TFTP recovery with a stock ROM.
> This project is not affiliated with Xiaomi and contains no Xiaomi firmware. You download the stock ROM yourself.

![DNS over HTTPS settings](docs/images/doh-resolvers.png)

All pages: [Screenshots](docs/screenshots.md).

## Build

You need a Linux PC with x86_64:

- `git`, `openssl`, OpenSSH (`ssh`, `scp`),
- Python 3 with `venv` and `pip`,
- ImageMagick 7 (`magick`) with DejaVu Sans,
- `tar` that reads `.tar.zst`: bsdtar, or GNU tar with `zstd` installed,
- the libraries the downloaded tools need: `liblz4`, `liblzma`, `liblzo2`, `libz` and `libzstd`. Debian and Ubuntu: `liblz4-1 liblzma5 liblzo2-2 zlib1g libzstd1`. Arch: `lz4 xz lzo zlib zstd`.

    git clone --recurse-submodules https://github.com/RieGan/rd15-firmware-patcher.git
    cd rd15-firmware-patcher
    tools/setup-work.sh        # once: downloads the unpack tools into work/, which is not committed
    build/build.py <stock firmware.bin>

The result is `out/<version>/root.ubi` with `SHA256SUMS` beside it. Stock 1.0.111 and 1.0.87 are known to build; only the 1.0.111 build was tested further, on a PC and on one router. If the build stops, [build/README.md](build/README.md) says what to do.

## Flash

Stock firmware must be running at `192.168.31.1` with SSH unlocked. [Opening SSH on stock firmware](docs/xmir-patcher.md) explains how to get SSH there. On stock 1.0.87 you have to [roll back to 1.0.81](docs/xmir-patcher.md#roll-back-from-1087-to-1081) first.

    build/flash.sh out/<version>/root.ubi

The script checks the image, runs read-only checks on the router, and asks before it writes anything. It writes the system slot that is not running and then boots it, so the previous system stays available as the way back. [Install](docs/install.md) has the full procedure and what to check afterwards.

## Documentation

| Guide | Content |
|---|---|
| [Install](docs/install.md) | Flash the image, check it, update later |
| [Rollback and recovery](docs/rollback.md) | The two system slots, switching back, returning to stock, TFTP recovery |
| [Opening SSH on stock firmware](docs/xmir-patcher.md) | Rolling back from 1.0.87 to 1.0.81; xmir-patcher: which steps work on this model, what they change, how to undo |
| [Screenshots](docs/screenshots.md) | Every page of the web UI |
| [Building for a new version](build/README.md) | What the patcher changes, what to do when the build stops |
| [Testing without a router](tools/emulator/README.md) | Run the built image on a PC |

## Repository layout

```
build/                  the patcher
  build.py              turns a stock ROM into root.ubi
  flash.sh              writes an image to the router
  check-update.py       reports a newer RD15 release
  strings.py, en.json   the English translation
  files/, vendor/       the files and the DNS-over-HTTPS proxy it adds
docs/                   the guides and screenshots
third_party/
  xmir-patcher/         git submodule: opens SSH on stock firmware
  miwifi-repair/        TFTP recovery tool, with a fix for PCs running firewalld
tools/
  setup-work.sh         downloads the unpack tools into work/
  emulator/             runs the built image on a PC
out/, work/             created locally; not committed
```

## Third-party tools

| Tool | Used for | How it is included |
|---|---|---|
| https-dns-proxy | DNS over HTTPS inside the image | `build/vendor/` (MIT) |
| xmir-patcher | Opens SSH on stock firmware | submodule `third_party/xmir-patcher` |
| miwifi-repair | TFTP recovery when nothing boots | copy in `third_party/miwifi-repair` (MIT), with one fix |
| squashfs-tools, mtd-utils, qemu-user-static, ubi_reader | Unpack and repack the image; emulator | downloaded by `tools/setup-work.sh` |

Sources, versions and licences: [THIRD_PARTY.md](THIRD_PARTY.md).

## Licence

Apache-2.0, see [LICENSE](LICENSE). Third-party components keep their own licences; see [THIRD_PARTY.md](THIRD_PARTY.md).
