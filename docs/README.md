# Documentation

Guides for the custom firmware of the Xiaomi BE3600 2.5G (RD15). The firmware is built from a stock Xiaomi release with `build/build.py`; how that works is in [build/README.md](../build/README.md).

The image built from stock 1.0.111 was flashed on one real router with `build/flash.sh`, on 26 December 2026, from another third-party firmware. Everything else was tested on a PC. Each guide marks which of its steps were run on a real router and which were not.

- [Install](install.md): put the image on the router with `build/flash.sh`, then check it.
- [Screenshots](screenshots.md): every page of the web UI.
- [Rollback and recovery](rollback.md): the two system slots, switching back to the old system, returning to stock firmware, and TFTP recovery when nothing boots.
- [Opening SSH on stock firmware with xmir-patcher](xmir-patcher.md): needed only for stock firmware without SSH.
- [Testing without a router](../tools/emulator/README.md): run the built image on a PC.
