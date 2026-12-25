# Install

This is a custom firmware for the Xiaomi BE3600 2.5G (RD15). `build/build.py` turns a stock Xiaomi release into `root.ubi` with an English web UI, no cloud or statistics services, no automatic updates, SSH on every boot and optional DNS over HTTPS (DoH).

*Tested: run once on an RD15, on 26 December 2026, with the 1.0.111 image, from slot 0 to slot 1. The router answered again about 3 minutes after the flash. Flashing from stock firmware or from an older build of this firmware was not run; the script does the same there.*

## What you need

- A PC with a network cable to a LAN port of the router.
- Stock Xiaomi firmware, or an older build of this firmware, running at `192.168.31.1` with SSH unlocked. To unlock stock firmware, see [xmir-patcher.md](xmir-patcher.md). Stock 1.0.87 has to be [rolled back to 1.0.81](xmir-patcher.md#roll-back-from-1087-to-1081) first.
- Your internet login, if your provider uses PPPoE. You may have to enter it again after the flash.
- Another way online for the PC, such as a phone, or a saved copy of these guides. The router has no internet until its new system is set up.
- A built image, `out/<version>/root.ubi`, with `SHA256SUMS` beside it. Build it on the PC with `build/build.py <stock .bin>` as described in the main `README.md` and in `build/README.md`. `build/check-update.py` reports whether a newer RD15 release exists.
- About 10 minutes.
- A settings backup, if you want one: Common settings > System settings > Backup and restore.

![System settings, with Backup and restore](images/system-settings.png)

## What gets overwritten

`flash.sh` writes the slot that is not running, then boots it. The system that was running stays in its slot as the way back. Settings are shared by both slots and are kept. So are the files that xmir-patcher leaves on stock firmware when it unlocks SSH; see the next section before you install.

Going back, switching slots and recovery are in [rollback.md](rollback.md).

## Remove leftover patches from xmir-patcher

xmir-patcher unlocks SSH on stock firmware with a script in `/etc/crontabs/patches/` and an entry in the firewall configuration. Both are stored in `/data`, the partition both slots share, so they carry over to this firmware. Its language patch, if installed, is stored the same way; once per boot, when the firewall starts, it copies the web UI files into RAM and mounts the copies over the originals.

This firmware has SSH on every boot and its own English web UI. It does not need either patch. On the tested router both carried over: SSH worked with the SSH patch still there, but the language patch was active and replaced parts of this firmware's web UI.

The SSH patch is there if you ran the tool's "Install permanent SSH" step. The language patch is there if you ran its "Install EN/RU languages" step; that step does not report whether it finished, so check. On this firmware the SSH patch does nothing useful: it only restarts the SSH server once per boot.

**On the router, over SSH, in the stock system or in this firmware**, see what is there:

```sh
ls /etc/crontabs/patches
uci show firewall | grep auto_
```

`ssh_patch.sh` or `auto_ssh_patch` is the SSH patch; `lang_patch.sh`, `base.*.lmo` or `auto_lang_patch` is the language patch.

If the language patch is there and stock firmware is running, remove it before you install: menu item 8, then 5 ("Uninstall EN/RU languages"), as described in [xmir-patcher.md](xmir-patcher.md). If this firmware is already running, do not use the tool, because it copies saved stock files back into the web UI; use the commands below. The SSH patch can stay until after the install.

If you cannot run the tool, remove the stored files by hand instead. **On the router, over SSH.** For the language patch:

```sh
uci delete firewall.auto_lang_patch
uci commit firewall
rm -rf /etc/crontabs/patches/lang_backup /etc/crontabs/patches/lang_patch.sh /etc/crontabs/patches/base.*.lmo
```

In this firmware, also remove the copies that are already mounted, so that its own web UI shows again. An `umount` that reports "not mounted" or "Invalid argument" had nothing to remove:

```sh
umount /usr/lib/lua/luci
umount /usr/share/xiaoqiang
rm -rf /tmp/_usr_lib_lua_luci* /tmp/_usr_share_xiaoqiang* /tmp/lang_patch.log /tmp/luci-indexcache
luci-reload
```

For the SSH patch:

```sh
uci delete firewall.auto_ssh_patch
uci commit firewall
rm -f /etc/crontabs/patches/ssh_patch.sh
```

Without the SSH patch, stock firmware may not start SSH again after a reboot. So if you remove it before installing, do not reboot in between. After the install you can remove it on this firmware, where SSH does not depend on it.

*Tested: the language patch was removed with these commands on this firmware (26 December 2026); the web UI file checked afterwards matched the image again. The SSH patch commands were not run. They are the lines of the tool's own uninstall script, `data/ssh_uninstall.sh`, that touch stored files.*

## Install

1. On the PC, check the image:

   ```sh
   cd out/<version> && sha256sum -c SHA256SUMS
   ```

2. On the PC, from the project folder, run the script:

   ```sh
   build/flash.sh out/<version>/root.ubi
   ```

   The script first checks the image against `SHA256SUMS`. Then it connects over SSH and runs read-only checks on the router. It checks that:

   - the model is RD15;
   - the boot slot is 0 or 1, and so which slot is the target;
   - the target partition exists and has size `02a00000`;
   - the target is not the running system;
   - `/tmp` has at least 40960 kB free;
   - `ubiformat` is present.

   Nothing is written until you type `FLASH`. All of these checks passed on the tested router.

3. With stock firmware running from slot 1, the script prints this banner. The `Router:` and `Image:` lines differ on your PC:

   ```text
   Router:  192.168.31.1, running from slot 1
   Target:  slot 0, /dev/mtd19
   Image:   <repository folder>/out/<version>/root.ubi

   The system in slot 0 WILL BE OVERWRITTEN. The running one stays as fallback.
   Slots alternate: each flash replaces the system that is not running.
   ```

   The `Target:` line comes from the router: it names the slot that is not running.

4. Type `FLASH` at the prompt:

   ```text
   Type FLASH to continue: FLASH
   ```

   Any other answer stops with `ABORT: cancelled, nothing was changed`. Type it in a terminal: an answer piped into the script is lost, and the script then stops at the prompt without changing anything.

5. The script then does the rest without asking:

   1. Copies the image to `/tmp/root.ubi` on the router.
   2. Reads its hash there and compares it with the PC.
   3. Runs `ubiformat` on the target partition.
   4. Sets `flag_boot_rootfs` and `flag_last_success` to the target slot.
   5. Reboots the router.

   If it stops, the message tells you what state the router is in:

   | Message | State |
   |---|---|
   | `ABORT: <image> not found`, `ABORT: <folder>/SHA256SUMS not found` | Nothing changed. The router was not contacted. Run the command from the project folder, with the path shown above. |
   | `ABORT: <image> does not match SHA256SUMS` | Nothing changed. The router was not contacted. Rebuild the image with `build/build.py`. |
   | `ABORT: router check failed` | Nothing changed. The reason line printed before it says which check failed. The same message appears when the SSH connection itself fails. |
   | `ABORT: unexpected router reply: <reply>` | Nothing changed. The router's answer was not in the expected form. Check which system is running and its slot number over SSH. |
   | `ABORT: cancelled, nothing was changed` | Nothing changed. |
   | `ABORT: copy failed, nothing was changed` | Nothing changed. Check the connection and free space in `/tmp`, then run the script again. |
   | `ABORT: cannot read the copied image, nothing was changed` | Nothing changed. |
   | `ABORT: the copied image is damaged, nothing was changed` | Nothing changed. Run the script again. |
   | `ABORT: ubiformat failed. Slot <target> is not bootable; boot flags are unchanged, the router keeps using slot <running>.` | The target slot is half-written and cannot boot. The boot flags still point to the running slot, so the router keeps working. Run the script again. |
   | `ABORT: could not switch slots. Check 'nvram get flag_boot_rootfs' before rebooting.` | The new image is written, but the boot flags may not be set. Check them over SSH before you reboot. See [rollback.md](rollback.md). |

## Check it

1. Wait about 3 minutes.
2. Open <http://192.168.31.1> and hard-refresh the browser (Ctrl+Shift+R).

   ![Login page](images/login.png)

3. Log in with the web admin password you already had on stock or custom firmware. If the router has no Xiaomi settings, the setup wizard starts instead.
4. Open Common settings > System settings. It shows "Current version" followed by the number of the stock version you built from.

   ![System settings showing the current version](images/system-settings.png)

5. On the PC, log in over SSH:

   ```sh
   ssh -o HostKeyAlgorithms=ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa root@192.168.31.1
   ```

   For the root password, see `build/README.md`. If it is still `root`, change it now with `passwd`. Telnet listens too, as in stock firmware, with the same password. The firewall blocks both from the internet side, but anyone on your network can reach them.

6. Check DNS over HTTPS: open Advanced settings > DNS over HTTPS and switch it on. The status becomes "On and working".

   ![DNS over HTTPS, on and working](images/doh-on.png)

   If it does not, read the reason on the router over SSH with `logread` or in `/tmp/messages`.

   *Tested: on 26 December 2026, with Cloudflare; the page showed "On and working".*

## No internet after the flash

The router uses the connection type stored in its Xiaomi settings. If that is DHCP and your provider uses PPPoE, there is no internet, and all four ports are shown as LAN.

Open the internet settings in the web UI, choose PPPoE and enter your login. The router then finds the port that the modem or ONT is plugged into and uses it as the WAN port. The first connection can take about a minute.

![Internet settings](images/internet-settings.png)

*Tested: on 26 December 2026, with the ONT in port 1. The setting was made over SSH with the function that the web page calls, not in the page itself. Whether the router reconnects by itself after a reboot was not tested.*

## What is different from stock

- English web UI.
- No cloud or statistics services.
- No automatic updates.
- SSH on every boot.
- The Mi WiFi and Mi Home apps cannot control the router.
- DNS over HTTPS, off by default.

## Updating later

1. On the PC, run `build/check-update.py` to see whether a newer RD15 release exists.
2. Build it with `build/build.py <file.bin>`. `build/README.md` lists what to do if the build stops.
3. Flash it with the same command and the new path:

   ```sh
   build/flash.sh out/<version>/root.ubi
   ```

Each update replaces the older of the two systems. The one that was running stays as the way back.

## If something goes wrong

| What you see | What it means | What to do |
|---|---|---|
| SSH cannot connect | The router is not reachable at `192.168.31.1`, or SSH is not unlocked. | Check the cable and your PC's address. Make sure stock firmware or this firmware is running, with SSH unlocked. |
| The router works but there is no internet | The stored connection type does not match your provider. | See [No internet after the flash](#no-internet-after-the-flash). |
| The web UI looks different from the [screenshots](screenshots.md) | xmir-patcher's language patch may still be active. | See [Remove leftover patches](#remove-leftover-patches-from-xmir-patcher). |
| SSH reports "Their offer: ssh-rsa" | The router's SSH server accepts only `ssh-rsa`, and you ran plain `ssh`. | Use the full command from "Check it". `flash.sh` adds these options itself for `192.168.31.1`. |
| `ABORT: router check failed`, with reason lines before it | A read-only check failed. The reason line is one of: `model is not RD15`; `flag_boot_rootfs is "<value>", expected 0 or 1`; `partition <name> not found`; `partition <name> has size <size>, expected 02a00000`; `running system not found`; `mtd<N> holds the running system`; `/tmp has only <N> kB free, need 40960`; `ubiformat missing`. The same message also appears when the SSH connection itself fails. | Nothing was changed. Fix the cause named in the reason line, or stop if the router is not an RD15. |
| `ABORT: copy failed, nothing was changed` | The copy to `/tmp/root.ubi` failed. | Nothing was changed. Check the connection and free space in `/tmp`, then run the script again. |
| `ABORT: <file> not found`, `ABORT: <folder>/SHA256SUMS not found`, `ABORT: <file> does not match SHA256SUMS` | The image or its `SHA256SUMS` is missing, or the image differs from its recorded hash. These are checked before the router is contacted. | Nothing was changed. Run the command from the project folder with the path shown above, or rebuild the image with `build/build.py`. |
| `ABORT: unexpected router reply: <reply>` | The router's answer to the slot check was not in the expected form. | Nothing was changed. Check which system is running and its slot number over SSH. |
| `ABORT: ubiformat failed. Slot <target> is not bootable; boot flags are unchanged, the router keeps using slot <running>.` | Writing the target slot failed part way. | The router keeps using the running slot. Run the script again. |
| `ABORT: could not switch slots. Check 'nvram get flag_boot_rootfs' before rebooting.` | The image is written, but setting the boot flags failed. | Do not reboot yet. Over SSH, run `nvram get flag_boot_rootfs` and see [rollback.md](rollback.md). |
| The router does not answer after 5 minutes | The new system may not have booted. | See "Recover when the router does not boot" in [rollback.md](rollback.md). |
