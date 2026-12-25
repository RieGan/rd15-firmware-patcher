# Screenshots

These are the pages of the web UI. Each is captured full-page, 1280 px wide, from the image built from stock 1.0.111, running in an emulator on a PC ([tools/emulator](../tools/emulator/README.md)). The footer therefore shows "MAC address: NULL", and values that need hardware are empty. On the router they are filled in.

The emulator has no Wi-Fi hardware. The router writes its wireless configuration file at boot and the emulator does not, so two pages could only be captured after a placeholder file was added. They are marked below.

## Login

![Login page](images/login.png)

## Common settings

### System settings

![System settings: current version 1.0.111, update check, upload log, factory reset, backup and restore, plugin installation, time zone settings](images/system-settings.png)

### Manual update

The dialog says "Only firmware signed by Xiaomi is accepted here."

![System settings with the Manual update dialog open](images/manual-update.png)

### Wi-Fi settings

Emulator artefact: the "Wi-Fi settings" and "Guest Wi-Fi" blocks are empty, because the emulator has no Wi-Fi hardware. On the router they hold the network name and password fields.

![Wi-Fi settings](images/wifi-settings.png)

### Internet settings

Emulator artefacts: the IPv4 information is empty, a grey "in type" placeholder shows, the dropdowns are plain, and the page says "No broadband Ethernet cable detected".

![Internet settings](images/internet-settings.png)

### Switch work mode

The dialog offers router mode, wireless repeater and wired repeater.

![Internet settings with the Switch work mode dialog open](images/switch-work-mode.png)

### Security center

Captured with the placeholder wireless configuration; without it this page returns an error in the emulator.

![Security center](images/security-center.png)

### LAN settings

Emulator artefacts: the LAN IP and mask are blank, and DHCP shows as off.

![LAN settings](images/lan-settings.png)

## Advanced settings

### Smart QoS

The page that "Advanced settings" in the top bar opens. Captured with the same placeholder as Security center. Artefact: the speeds show "-- MB/s", because the emulator has no Internet connection.

![Smart QoS](images/smart-qos.png)

### DDNS

![DDNS](images/ddns.png)

### Port forwarding

![Port forwarding](images/port-forwarding.png)

### VPN

![VPN](images/vpn.png)

### DNS over HTTPS

Switch off, "Status: Off", Cloudflare preselected. This is the state after flashing and after a factory reset.

![DNS over HTTPS, off](images/doh-off.png)

Switch on, "Status: On and working".

![DNS over HTTPS, on and working](images/doh-on.png)

The resolver list open: Cloudflare, Cloudflare Security (blocks malware), Quad9 (blocks malware), Google, AdGuard (blocks ads and trackers), Custom.

![DNS over HTTPS, resolver list open](images/doh-resolvers.png)

### Custom ports

![Custom ports](images/custom-ports.png)

## Pages not shown

- **Router status:** the emulator shows no values there: no devices, no Wi-Fi names and no Internet connection.
