# Third-party software and sources

This project contains no Xiaomi firmware. It patches a stock ROM that you download yourself.

## Included

| Component | Where | Licence | Source |
|---|---|---|---|
| https-dns-proxy 2021-11-22-3, prebuilt package for `arm_cortex-a7_neon-vfpv4` | `build/vendor/` | MIT | https://github.com/aaront10/https-dns-proxy |
| miwifi-repair, with a fix for PCs running firewalld | `third_party/miwifi-repair/` | MIT | https://github.com/devilAPI/miwifi-repair at commit `6406f091975c668ede3b077a5d6a86a753ea7406`; the change is in `firewalld.patch` and `PATCH.md` there |
| xmir-patcher | `third_party/xmir-patcher/` (git submodule) | none stated upstream | https://github.com/openwrt-xiaomi/xmir-patcher at commit `16a46e350e3de2cb3415ab2cb652df53783998dc` |

`build/xiaomi_public.pem` is Xiaomi's public signing key, read from the stock firmware and used only to verify a ROM. `build/strings.json`, `build/baseline.json` and `build/en.json` hold text and settings read from the stock firmware, with English translations. The screenshots in `docs/images/` show the router's web interface.

## Downloaded by `tools/setup-work.sh`, not included

| Tool | Use | Licence |
|---|---|---|
| squashfs-tools (Arch Linux package) | `unsquashfs`, `mksquashfs` | GPL-2.0-or-later |
| mtd-utils (Arch Linux package) | `ubinize` | GPL-2.0-only |
| qemu-user-static (Arch Linux package) | `qemu-arm-static` for the emulator | GPL-2.0 and others; see the package |
| ubi_reader 0.8.16 (PyPI) | `ubireader_*` | GNU GPL |
