# Local change to miwifi-repair

This is a copy of https://github.com/devilAPI/miwifi-repair at commit
`6406f091975c668ede3b077a5d6a86a753ea7406` with one change, `firewalld.patch`.

On Linux, when `firewall-cmd` is running, the tool moves the interface it serves on to the
firewalld zone `trusted` before it starts and moves it back to its previous zone when it exits.
Without this, firewalld drops the router's DHCP and TFTP requests and the tool waits forever.
The tool prints `Moved <interface> to firewalld zone 'trusted'` and
`Restored firewalld zone of <interface>`.

Tested once, on 18 December 2026, on Arch Linux with firewalld, recovering an RD15 with stock firmware 1.0.81.
