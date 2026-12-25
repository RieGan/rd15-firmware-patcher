# Rollback and recovery

The router keeps two complete systems in flash and boots one of them. You can switch back to the other one with two `nvram` flags, or, if nothing boots, reinstall stock Xiaomi firmware from the PC over TFTP. Read [How the two slots work](#how-the-two-slots-work) before you flash anything. Every flash replaces one of the two systems.

Each procedure below has an italic status line that says whether it was run on a real router. Where something was never run, the text says so.

## Pick your situation

| Your situation | Go to |
|---|---|
| The new firmware works, but you want the old system back | [Switch to the other slot](#switch-to-the-other-slot) |
| You want stock Xiaomi firmware back for good | [Go back to stock firmware for good](#go-back-to-stock-firmware-for-good) |
| The router does not boot: no web UI, no SSH | [Recover when the router does not boot](#recover-when-the-router-does-not-boot) |
| Stock 1.0.87 is running and you need 1.0.81 to open SSH | [Roll back from 1.0.87 to 1.0.81](xmir-patcher.md#roll-back-from-1087-to-1081) |
| You do not know which system is where | [Find out what is running](#find-out-what-is-running) |

## How the two slots work

The flash holds two system partitions of 42 MiB each (`02a00000` bytes):

| Slot | Partition | Name in `/proc/mtd` |
|---|---|---|
| 0 | mtd19 | `rootfs` |
| 1 | mtd20 | `rootfs_1` |

- `flag_boot_rootfs` (a bootloader variable, read and written with `nvram`) selects the slot to boot: `0` or `1`.
- `flag_last_success` records the last slot that booted. The tools in this project set it to the same value as `flag_boot_rootfs`.
- The settings of stock and custom firmware live in `/data` and are shared by both slots. They are in an encrypted volume mounted on `/data/etc`. The `nvram` variables are shared too.
- `build/flash.sh` always writes the slot that is **not** running, then switches to it. Every flash therefore replaces the older of the two systems. The system that was running stays in its slot as the way back.

*Tested: partition names and sizes were read from an RD15's `/proc/mtd` (stock 1.0.81, 18 December 2026); the rest comes from `build/flash.sh`. A flash with `flash.sh` was run once, from slot 0 to slot 1 (26 December 2026). The older Xiaomi settings were still there afterwards.*

### Which system is in which slot

Which system is where depends on what you flashed before. Two rules always hold:

- The first flash replaces the slot that is **not** running, so the system you flash from stays in its slot as the way back.
- Every later flash replaces the older of the two systems. After the second flash, neither original system is left.

To go back to stock firmware for good after that, use (b) or (c) under [Go back to stock firmware for good](#go-back-to-stock-firmware-for-good). [Find out what is running](#find-out-what-is-running) shows how to read the slots.

## Find out what is running

**On the PC.** See which address answers:

| Address | System |
|---|---|
| `192.168.31.1` | Stock Xiaomi firmware or this custom firmware |

Stock and custom firmware look the same from outside. Open the web UI: **Common settings > System settings** shows the version. This firmware shows the stock version it was built from; stock firmware shows its own version.

**Over SSH.** Log in first. For the root password, see `build/README.md` for this firmware and [xmir-patcher.md](xmir-patcher.md) for stock firmware.

```
ssh -o HostKeyAlgorithms=ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa root@192.168.31.1
```

Stock firmware accepts SSH only after it has been unlocked (see [xmir-patcher.md](xmir-patcher.md)).

Then run on the router:

```
nvram get flag_boot_rootfs
grep rootfs /proc/mtd
```

- `nvram get flag_boot_rootfs` prints `0` or `1`: the slot that is set to boot.
- The `grep` prints three lines. Only `mtd19 ... "rootfs"` (slot 0) and `mtd20 ... "rootfs_1"` (slot 1) are the slots. It does not say which one is running.

To read the running version:

```
/usr/sbin/bootinfo
```

It prints `ROM    ver:` with the contents of the version file, a `System    :` line and `KERNEL    :` with the kernel command line. `Dual - 1` and `Dual - 2` on the System line come from `flag_boot_rootfs`, so they show the flag, not the running system. Only the kernel command line names the partition that is running: `ubi.mtd=rootfs` or `ubi.mtd=rootfs_1`.

*Tested: `nvram get flag_boot_rootfs` and `grep rootfs /proc/mtd` on stock 1.0.81 (18 December 2026). `bootinfo` was read from the firmware's files; it was not run.*

## Switch to the other slot

Use this when the other system is still intact and you want it back. It keeps your settings and takes about 3 minutes.

1. Find the slot you are in (see above) and take the other number.
2. Log in over SSH to the system that is running, and run:

   To boot slot 0:

   ```
   nvram set flag_boot_rootfs=0; nvram set flag_last_success=0; nvram commit; reboot
   ```

   To boot slot 1:

   ```
   nvram set flag_boot_rootfs=1; nvram set flag_last_success=1; nvram commit; reboot
   ```

The commands are the same on stock and custom firmware. For the login, see [Find out what is running](#find-out-what-is-running).

| You are in | Slot to use | System you get | Its address |
|---|---|---|---|
| Slot 0 | 1 | whatever is in slot 1 (see the [table](#which-system-is-in-which-slot)) | `192.168.31.1` for stock and custom firmware |
| Slot 1 | 0 | whatever is in slot 0 | same rule |

**What to expect:** the router reboots and is silent for about 3 minutes. Then the other system answers. Hard-refresh the browser (Ctrl+Shift+R). Your settings are still there, because stock and custom firmware share `/data`.

**If the router does not come back:** if it does not answer after 5 minutes, power-cycle the router once and wait 3 more minutes. If it still does not answer, go to [Recover when the router does not boot](#recover-when-the-router-does-not-boot).

*Tested: the flag change was done once on an RD15 (18 December 2026), from stock 1.0.81 in slot 1 to another system in slot 0, with a script that sets the same flags, and once by `flash.sh` itself, from slot 0 to this firmware in slot 1 (26 December 2026). Switching back from this firmware, and the commands typed by hand, were not run on a router.*

## Go back to stock firmware for good

Pick the first way that applies. It is listed from least to most destructive.

### (a) Boot the stock slot while it still exists

Use [Switch to the other slot](#switch-to-the-other-slot). Keeps your settings. Nothing is lost.

This works only while the stock system is still in its slot. Flashing twice replaces both original systems. After that, use (b) or (c).

An SSH unlock made with xmir-patcher is stored under `/data`, which both slots share, and its `ssh_en=1` lives in the shared `nvram`. That the unlock still works after you switch back was not tested.

*Tested: never run on a router.*

### (b) Upload a signed stock ROM in the web UI

On this firmware: **Common settings > System settings > Manual update**. The page accepts only firmware signed by Xiaomi.

![Manual update dialog on System settings](images/manual-update.png)

The custom `root.ubi` cannot be installed this way. An official ROM should be accepted (`build/README.md`), but that is **not tested**.

Whether an equal or newer signed ROM installs this way was never tried. What is known, from several attempts on stock 1.0.87 (17 November 2026): the router refuses a version lower than the current one; uploads through the API were rejected whatever headers and file names were used; and four large uploads in a row made the web server hang until a power cycle. Nothing was written in any of them. What the web update would erase, and which slot it would write, is not known.

*Tested: never completed on a router. Not tried on this custom firmware.*

### (c) TFTP recovery

Reinstalls a stock ROM from the PC, even when the router does not boot. Follow [Recover when the router does not boot](#recover-when-the-router-does-not-boot). It is the only way that has worked here.

### What is lost, and SSH afterwards

| Way | Settings | The other slot |
|---|---|---|
| (a) boot the stock slot | kept | untouched |
| (b) web upload | not known | not known |
| (c) TFTP | the router came up with factory settings; whether `/data` survived is not known | which partitions the bootloader writes is not known; assume both systems may be lost |

Stock firmware has no SSH unless it is unlocked. After (c) the tested router came up without SSH. Whether (b) or (c) removes an unlock that exists is not known: the xmir-patcher unlock is stored in `/data`, which an update may keep. Check with `nvram get ssh_en` and by logging in. If it is locked, [xmir-patcher.md](xmir-patcher.md) is the way to unlock it.

## Recover when the router does not boot

Use this when there is no web UI and no SSH on either address, after a power cycle and a 5-minute wait.

*Tested: 18 December 2026, once, with stock 1.0.81. Everything below comes from that one run and from the tool.*

**You need:**

- The PC and a network cable from its Ethernet port to a LAN port of the router. This is what the tool's instructions say; the tool configures the Ethernet interface.
- A stock ROM file, for example `miwifi_rd15_firmware_89297_1.0.81.bin` (28,836,864 bytes). Xiaomi publishes them; the feed that `build/check-update.py` reads links to them too, at https://xmfirmwareupdater.com/routers/rd15. Only 1.0.81 has been tried.
- The tool `third_party/miwifi-repair/miwifi-repair.py` in this repository: a copy of [miwifi-repair](https://github.com/devilAPI/miwifi-repair) with a fix for PCs that run firewalld (`PATCH.md` in that folder). It only runs a DHCP, BOOTP and TFTP server on the PC. It writes nothing to the router.
- `sudo` and Python 3.
- The name of the PC's Ethernet interface (`ip link` lists them; below it is written as `<interface>`).

**Steps:**

1. On the PC, from the repository folder, start the tool:

   ```
   sudo ./third_party/miwifi-repair/miwifi-repair.py <stock .bin> -i <interface>
   ```

   It sets the PC to `192.168.31.100` and prints the firmware name and size, `Server IP: 192.168.31.100`, and `Waiting for router to request firmware...`.

2. Put the router into recovery mode (the tool's own instructions):
   1. Unplug the power.
   2. Hold the reset button (the pinhole on the back).
   3. Plug the power in while holding it.
   4. Keep holding for about 10 seconds. The LED blinks rapidly.
   5. Release.

   On the tested router the LED blinked rapidly while the button was held and went dark after it was released.

3. Wait for the tool to print:

   ```
   Firmware sent successfully!
   The router will now flash the firmware and reboot.
   ```

   The tool then restores the PC's network settings (on a PC with firewalld and NetworkManager it prints `Restored firewalld zone of <interface>` and `Returned <interface> to NetworkManager`).

4. **Wait for the router to come back.** The tool says the flash may take 2 to 5 minutes and warns not to switch the router off during that time. On the tested router it did not come back by itself: the LED blinked blue for about 3 minutes and the router did not answer. Only after a power cycle, about 10 minutes after the transfer, did it answer by ping, and the web UI worked although the LED was still red. So wait at least 5 minutes, and power-cycle only if the router does not come back by itself.

**Result on the tested router:** stock 1.0.81 at `192.168.31.1`, in the state of a new router: the web UI reported `"inited":0` (the setup wizard starts again), and there was no SSH. It has to be added afterwards with [xmir-patcher](xmir-patcher.md).

**What is not known:** which partitions the bootloader rewrites during recovery (only the rootfs slots, or more); whether `/data` and `nvram` survive; whether another ROM version works; what the LED means in each phase beyond what is written above.

**PC firewalls.** On the tested PC, firewalld dropped the router's DHCP and TFTP traffic, and the first attempt got no request from the router. That is why the copy of the tool in this repository moves the interface to the firewalld `trusted` zone while it serves and moves it back on exit. With another firewall, let the router's DHCP and TFTP traffic through on that interface (the tool uses UDP ports 67, 68 and 69). This was not tested with any other firewall.

## Automatic fallback

Facts, from the files of the stock firmware and from a dump of the bootloader partition `0APPSBL` taken with xmir-patcher. Nothing was run on a router. The bootloader's logic was not disassembled; only its text strings were read.

**Facts:**

- `etc/init.d/key_services_boot_check` runs during boot (start script S51). If one of the start scripts `boot`, `messagingagent.sh`, `dnsmasq` or `network` exited with an error, it sets the failure flag of the current slot (`flag_try_sys1_failed` for slot 0, `flag_try_sys2_failed` for slot 1) and reboots. This firmware watches `boot`, `dnsmasq` and `network`, because the cloud agents are stubbed.
- `etc/init.d/boot_check` runs at the end of boot (start script S99). It sets `flag_boot_success=1`, clears both `flag_try_sys1_failed` and `flag_try_sys2_failed`, and sets `flag_last_success` to the slot that booted.
- The bootloader contains the flag names `flag_try_sys1_failed`, `flag_try_sys2_failed`, `flag_last_success`, `flag_boot_success` and `flag_boot_rootfs`. It also contains the messages `Boot failure detected on both systems` and `both image failed %d counts, reset all fail flags.`.
- It also contains a network boot routine ("boot image via network using DHCP/TFTP protocol"). The reset-button recovery most likely uses it; that was not checked.

**Inference, not observed:**

- The bootloader is built to switch to the other slot when the selected one is marked failed.
- A system sets that mark only if it boots far enough to run its scripts. A system that does not start at all (damaged image, kernel that does not boot) sets nothing, so this mechanism does not catch it.
- If both slots are marked failed, the bootloader clears the failure flags. Whether it also resets settings is not known.

Do not rely on automatic fallback. If a flashed system does not start, [TFTP recovery](#recover-when-the-router-does-not-boot) is the way that has worked on a real router.

## What must never be written, and backups

`flash.sh` and the slot switch write one system partition, `rootfs` (mtd19) or `rootfs_1` (mtd20), and the bootloader variables, which are stored outside them. Which partitions TFTP recovery writes is not known. Do not write any other partition yourself. In particular, never write:

- the bootloader chain: `0:SBL1`, `0:SBL1_1`, `0:MIBIB`, `0:BOOTCONFIG`, `0:BOOTCONFIG1`, `0:QSEE`, `0:QSEE_1`, `0:DEVCFG`, `0:DEVCFG_1`, `0:TME`, `0:TME_1`, `0:CDT`, `0:CDT_1`, `0:APPSBLENV`, `0:APPSBL`, `0:APPSBL_1`, `0:TRAINING`
- `bdata`
- `0:LICENSE`, `crash` and `overlay`. `overlay` holds `/data`, the settings.
- `0:ART`, the radio calibration. It holds data that is unique to each router. Keep a backup of it (see below).

**Backups.** xmir-patcher's "Create full backup" step writes one file per partition to `backups/` inside its folder, named `mtd<N>_<name>.bin`, for example `mtd17_0ART.bin`, `mtd21_bdata.bin`, `mtd19_rootfs.bin` and `mtd20_rootfs1.bin`. When it is done, compare the list with the router's `/proc/mtd` and check that the files are not empty: on the tested router `mtd26_cfg.bin` was empty, so that partition was not saved, and the tool printed `Completed!` all the same. No procedure to restore a backup has been tested, and none is given here. Keep a copy of the folder somewhere other than the PC.

**Stock ROM files.** File names and MD5 sums of the stock ROMs that were used, to check a download:

| File | Version | Note |
|---|---|---|
| `miwifi_rd15_firmware_89297_1.0.81.bin` | 1.0.81 | The only ROM used for TFTP recovery. MD5 `497b33b0e8c2a55754f3e03388e89297`. |
| `miwifi_rd15_1.0.87.bin` | 1.0.87 | Builds with `build/build.py`. MD5 `7de36dad316ed26eb067badf7480321a`. |
| `miwifi_rd15_firmware_04476_1.0.111.bin` | 1.0.111 | The ROM the documented build was made from. MD5 `95241a61728bffee1fd41a45b3904476`. |
