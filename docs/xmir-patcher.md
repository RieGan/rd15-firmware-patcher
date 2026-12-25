# Opening SSH on stock firmware with xmir-patcher

Stock Xiaomi firmware has no SSH. [xmir-patcher](https://github.com/openwrt-xiaomi/xmir-patcher) can switch it on. It is included as a git submodule in `third_party/xmir-patcher`; run `git submodule update --init` if that folder is empty. This guide records what the tool does, which of its steps work on this router model, and how to check or undo it.

Each procedure below has an italic status line that says whether it was run on a real router. Where something was never run, or is not known, the text says so.

## 1. What it is for here

The custom firmware from this project starts an SSH server on every boot (`build/README.md`, section "SSH"). On that firmware nothing in this guide is needed.

xmir-patcher is for **stock** firmware — for example after a TFTP recovery puts the router back on an unmodified stock release ([rollback.md](rollback.md)). It is a collection of Python scripts that signs in to the router's web interface, uses command-injection exploits in that interface to run commands as root, and uses that access to switch on the router's own SSH server (`dropbear`). Everything afterwards — reading device information, backing up partitions, installing the permanent SSH patch — runs over SSH from the PC. Its own `README.md` calls it a "Firmware patcher for Xiaomi routers" and says only this about running it: install Python 3 and openssl, run `run.sh`.

It was tested on stock 1.0.81, where it worked. On stock 1.0.87 none of its exploits worked (section 3).

## 2. What was tested

*Tested on stock 1.0.81, 18 December 2026: steps 1, 2, 3, 4 and 6 of section 5 ran, in that order, and SSH worked afterwards. On stock 1.0.87, the same day, step 2 failed: none of the tool's exploits worked. The "Install EN/RU languages" step was started once on 1.0.81; its patch was found installed later (section 9). Nothing else was run on a router.*

## 3. Before you start

- Stock firmware running at 192.168.31.1, reachable from the PC.
- The web admin password, the one you sign in to the stock web UI with.
- On the PC: Python 3 and openssl. The tool's `README.md` says "Install python 3.8+ and openssl"; `run.sh` itself only checks that a `python3` binary exists.
- Once SSH is up it asks for the root password. Step 2 sets it to the tool's built-in default; after that it is whatever was set with "Change root password".

Firmware versions:

| Version | Result |
|---|---|
| 1.0.81 | Worked on one router (18 December 2026). |
| 1.0.87 | No way in was found. The injections were tried by hand (17 November 2026) and with this tool's Connect step (18 December 2026); all failed. [Roll back to 1.0.81 first](#roll-back-from-1087-to-1081). |
| 1.0.111 | Not known. Never tested with this tool. |

The web UI shows the version under system settings. On 1.0.81, go on to section 4.

### Roll back from 1.0.87 to 1.0.81

The web UI does not help here: stock 1.0.87 refuses to install a lower version. What worked is TFTP recovery, in which the router fetches the older ROM from the PC while it starts.

**This erases your settings.** The router comes back like a new one. Write down your internet login (for example PPPoE), Wi-Fi name and password first. The router is offline during the procedure, so do steps 1 and 2 while you still have internet.

1. On the PC, from the repository folder, download stock 1.0.81 from Xiaomi and check it:

   ```
   curl -O https://cdn.cnbj1.fds.api.mi-img.com/xiaoqiang/rom/rd15/miwifi_rd15_firmware_89297_1.0.81.bin
   echo "497b33b0e8c2a55754f3e03388e89297  miwifi_rd15_firmware_89297_1.0.81.bin" | md5sum -c
   ```

   Go on only if it prints `OK`.

2. Read [Recover when the router does not boot](rollback.md#recover-when-the-router-does-not-boot) once. It has the details of the steps below, and what to do about a PC firewall. The procedure is the same for a router that still works.

3. Connect the PC's Ethernet port to a LAN port of the router. Start the recovery tool. `ip link` lists the names to use for `<interface>`:

   ```
   sudo ./third_party/miwifi-repair/miwifi-repair.py miwifi_rd15_firmware_89297_1.0.81.bin -i <interface>
   ```

   Wait for `Waiting for router to request firmware...`.

4. Unplug the router's power. Hold the reset button, plug the power in while holding it, and keep holding for about 10 seconds, until the LED blinks rapidly. Then release it.

5. Wait for `Firmware sent successfully!` on the PC. **Do not switch the router off now;** it is writing the ROM. Wait at least 5 minutes. If the router does not come back by itself after that, power-cycle it once. The tested router needed this, about 10 minutes after the transfer.

6. Open <http://192.168.31.1> and go through the setup wizard. Set a web admin password; xmir-patcher asks for it. Check that the version is 1.0.81.

7. Do not install the firmware update that the web UI may offer, and switch automatic updates off if they are on. An update to 1.0.87 closes the way in again.

Then go on to section 4 to open SSH.

*Tested: 18 December 2026, once, from stock 1.0.87 to stock 1.0.81; SSH was then opened with this tool. The first attempt failed because of the PC's firewall, which the copy of the recovery tool in this repository now handles. Going back to 1.0.81 this way from any other version, such as stock 1.0.111, was not tested.*

## 4. Run it

**On the PC:**

```
cd third_party/xmir-patcher
./run.sh
```

`run.sh` refuses to run from any other folder: it checks for `./xmir_base/xmir_init.py` and exits with "Current working directory not correct!". It creates a Python virtual environment `venv/` inside the folder, installs `requirements.txt` into it when the SSH library `ssh2-python` is missing (`requests`, `pyftpdlib`, `ssh2-python` and their dependencies), and then starts the menu with `python3 menu.py`.

*Tested: run on 18 December 2026.*

The main menu, exactly as `menu.py` prints it (the IP in item 1 comes from `config.txt` in the tool folder):

```
==========================================================

Xiaomi MiR Patcher

 1 - Set IP-address (current value: 192.168.31.1)
 2 - Connect to device (install exploit)
 3 - Read full device info
 4 - Create full backup
 5 - Install EN/RU languages
 6 - Install permanent SSH
 7 - Install firmware (from directory "firmware")
 8 - {{{ Other functions }}}
 9 - [[ Reboot device ]]
 0 - Exit
```

Item 8 shows the extended functions:

```
----------------------------------------------------------

Xiaomi MiR Patcher (extended functions)

 1 - Set IP-address (current value: 192.168.31.1)
 2 - Change root password
 3 - Read dmesg and syslog
 4 - Create a backup of the specified partition
 5 - Uninstall EN/RU languages
 6 - Set kernel boot address
 7 - Install Breed bootloader
 8 - __test__
 9 - [[ Reboot device ]]
 0 - Return to main menu
```

`config.txt` stores the router's IP address. The tool writes no password to disk.

## 5. The steps

*Tested on stock 1.0.81 (18 December 2026). Every step runs on the PC through the menu, and each one starts its own script. Each script keeps its settings in a block of shared memory that it removes when it ends, so a password you type is used only within that step. A later step that needs one tries the tool's default password first and asks again if that fails.*

### 1 — Set IP-address

Asks: `Enter device IP-address:`. Type `192.168.31.1`. The value is stored in `config.txt` and shown in the menu from then on. Nothing else changes.

### 2 — Connect to device (install exploit)

Runs `connect.py`. It first detects the device and prints the model name and ROM version it found. If SSH already answers on port 22, the step stops with "SSH server already installed and running" — there is nothing to do, go straight to the step you wanted. Otherwise it asks:

```
Enter device WEB password:
```

and tries the exploit modules in order: `connect6` (the `start_binding`, `arn_switch`, `set_mac_filter` and `xqdatacenter` injections), then `connect5` (smartcontroller), then `connect7` (get_icon). Each injection is tested by setting a value through it and reading that value back; the first that works is used. Which one worked on the tested router was not recorded.

Through the working injection it then runs, as root on the router: an edit of `/etc/init.d/dropbear` that switches SSH on for every channel (the same edit as in the next section, found with a slightly different search text), `nvram set ssh_en=1` together with `boot_wait=on` and `bootdelay=3`, a reset of the root account's password, and `dropbear enable` plus `dropbear restart`. The tool's fallback path also sets `uart_en=1` and `bootmenu_delay=5`. The `connect5` module sets `ssh_en` and `telnet_en` itself. If the stock SSH server answers after that, the step ends with `#### SSH server are activated! ####`. If it does not, the tool falls back to telnet and to its own `dropbear` binary from `data/payload_ssh/` on port 122. Nothing is written to the PC in this step.

### 3 — Read full device info

Runs `read_info.py`. Asks nothing. It runs a long series of commands over SSH and writes `full_info.txt` in the tool folder: the partition table, kernel version and command line, all nvram values, the rootfs slot in use, bootloader and environment info. The raw outputs land in `outdir/`: `dmesg.log`, `mtd_list.txt`, `mtd_info.txt`, `mtd_fdt.txt`, `kcmdline.log`, `kver.txt`, `fw_ver.txt`, `nvram.txt`, and copies of the bootloader and `bdata` partitions. A previous `full_info.txt` is kept as `full_info_old.txt`.

`full_info.txt` and `outdir/nvram.txt` contain the serial number and other identifiers. Keep them to yourself.

### 4 — Create full backup

Runs `create_backup.py`. Asks nothing. It reads the partition list, then copies every partition to the PC: `dd` on the router in 20 MiB chunks, each chunk downloaded over SSH and appended to the file. Each partition lands as `backups/mtd<N>_<name>.bin`; an older copy of the same partition is kept as `.old`.

On the tested router it wrote 27 files. `backups/mtd26_cfg.bin` was empty, so that partition was not saved; the script prints `Completed!` regardless.

### 6 — Install permanent SSH

Runs `install_ssh.py`. Asks nothing beyond the SSH access itself. It first reads the flags in the `bdata` partition; if they are off, as they were on the tested router, it also uploads a kernel module from `kmod/` whose only job is to make `bdata` writable. It writes three scripts into `tmp/` in the tool folder (`ssh_patch.sh`, `ssh_install.sh`, `ssh_uninstall.sh`), uploads them to `/tmp` on the router, runs `/tmp/ssh_install.sh`, deletes the remote copies, and prints `Ready! The Permanent SSH patch installed.` What the install script changes is in the next section.

### Extended 2 — Change root password

Runs `passw.py`, from item 8 of the main menu. Asks:

```
Enter new password for root user:
```

It changes the root password over SSH, closes the connection, reconnects with the new password to check it, and prints `The root password has been changed.` Nothing is written to the PC. Step 2 always sets the root password to the tool's built-in default.

## 6. What "Install permanent SSH" changes on the router

*Tested: installed on stock 1.0.81 (18 December 2026); SSH worked afterwards. The changes below are taken from the tool's files.*

From `data/ssh_install.sh` and `data/ssh_patch.sh`:

- `/etc/crontabs/patches/ssh_patch.sh` — the patch script, moved there from `/tmp`.
- `nvram set ssh_en=1` and `nvram commit` — the flag stock firmware uses to switch SSH on.
- A firewall include:

  ```
  uci set firewall.auto_ssh_patch=include
  uci set firewall.auto_ssh_patch.type='script'
  uci set firewall.auto_ssh_patch.path='/etc/crontabs/patches/ssh_patch.sh'
  uci set firewall.auto_ssh_patch.enabled='1'
  uci commit firewall
  ```

  The firewall runs its include scripts at every start, which is what makes the patch run on every boot.
- The patch script itself then sets `ssh_en=1` again if it was lost, edits the init script with `sed -i 's/= "release"/= "XXXXXX"/g' /etc/init.d/dropbear` — the stock check that keeps SSH off on release-channel firmware no longer matches — and runs `/etc/init.d/dropbear enable` and `/etc/init.d/dropbear restart`. It writes `/tmp/ssh_patch.log` so it runs once per boot, not every minute.

The copy that menu 6 actually uploads also adds a cron line, `*/1 * * * * /etc/crontabs/patches/ssh_patch.sh`, to `/etc/crontabs/root`. In the standalone `data/ssh_install.sh` that method is switched off (`INSTALL_METHOD=2`); the firewall include is enough.

Menu 6 also patches the `bdata` partition. Its uploaded kernel module makes `bdata` writable, and the install script sets `telnet_en=1`, `ssh_en=1`, `uart_en=1` (telnet and serial console flags included) and `boot_wait=on` in it. On the tested router this step finished: `tmp/bdata_patch.log` in the tool folder contains `OK`.

Where all of this lives:

- The patch script and the firewall include are stored under `/data`: the firmware bind-mounts `/etc/crontabs` and `/etc/config` from there at boot. Both slots share `/data`, so flashing either slot keeps them, and the next system also runs `ssh_patch.sh` at every firewall start. The `dropbear` edit is made in a RAM copy of `/etc` and is lost at reboot; the patch script makes it again at the next start. On the tested router the patch and its firewall include were still there after the custom firmware was flashed (26 December 2026). Whether the stock slot is still unlocked the next time it boots has not been re-tested. The custom firmware of this project does not need the patch, because it has SSH on every boot; [install.md](install.md) says how to check for it and remove it.
- `nvram` and `bdata` are separate partitions shared by both slots, so `ssh_en=1` and the `bdata` flags survive the flash of either slot. What a TFTP recovery does to them is not known; on the tested router the unlock was applied after the last TFTP recovery.

## 7. Check that it worked

**On the PC:**

```
ssh -o HostKeyAlgorithms=ssh-rsa -o PubkeyAcceptedAlgorithms=+ssh-rsa root@192.168.31.1
```

This is the command from `build/README.md`. The two options are needed because the stock `dropbear` only offers the old `ssh-rsa` algorithm. It asks for the root password.

**Then on the router, over that SSH, in the stock system:**

```
nvram get ssh_en
```

It should print `1`.

*Tested: the SSH login and the value `ssh_en=1` were checked on the router afterwards (18 December 2026).*

## 8. Undo it

No menu item uninstalls the SSH patch. Neither the main menu nor the extended functions has such an entry (the extended item 5 uninstalls the language packs, not SSH).

`install_ssh.py` runs its uninstall when it is given an argument that starts with `u`. **On the PC, from the tool folder:**

```
./run.sh install_ssh.py uninstall
```

It uploads the uninstall script and runs it on the router.

*Not tested on a router.*

Or run the commands from `data/ssh_uninstall.sh` by hand. **On the router, over SSH, in the stock system:**

```
uci delete firewall.auto_ssh_patch
uci commit firewall
rm -f /etc/crontabs/patches/ssh_patch.sh
rm -f /tmp/ssh_patch.log
```

If a `ssh_patch.sh` line is present in `/etc/crontabs/root`, remove that line too and run `/etc/init.d/cron restart`; the uninstall script does this for what it calls the older version of the patch.

This is not a full undo. The uninstall removes the patch script, its firewall include and the log marker, but it contains nothing that clears `ssh_en` in nvram or the flags in `bdata`. The `dropbear` edit is in a RAM copy of `/etc` and is gone after the next reboot. Without the patch, stock firmware may not start SSH at boot, so run the tool's step 2 again if you need SSH later. The `bdata` flags stay until they are cleared with `bdata`, if that partition is writable. None of this was tested on a router.

## 9. The other menu items

- **5 — Install EN/RU languages.** Builds the English and Russian language files from the `.po` files in `data/` and installs a patch that adds them to the stock web UI: a script under `/etc/crontabs/patches/`, a firewall include and `luci.main.lang=en`. At every firewall start the script copies the web UI files into RAM, mounts the copies over the originals and unlocks the language menu. It was started once on the tested router, and it did finish: its files live in `/data`, and they carried over to the custom firmware, where the patch replaced parts of the web UI until it was removed (26 December 2026). [install.md](install.md) says how to check for it and remove it.
- **7 — Install firmware (from directory "firmware").** Uploads a firmware image placed in the tool's `firmware/` folder over SSH, writes it to the flash partitions, sets the boot flags and the boot slot, and reboots. Never used on a router.
- **Extended 6 — Set kernel boot address.** Changes which system slot the bootloader starts. Never used on a router; to switch slots, use the `nvram` commands in [rollback.md](rollback.md).
- **Extended 7 — Install Breed bootloader.** Writes the Breed bootloader into the bootloader partition, but only for the R3G, R3P and RM2100 models. On the RD15 it stops with "Breed bootloader cannot be installed on this device!" before writing anything. Never used on a router.
