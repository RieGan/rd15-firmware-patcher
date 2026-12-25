# Screenshots

These are the pages of the web UI, captured on a real RD15 running the image built from stock 1.0.111 (26 December 2026). The one exception is marked. Grey blocks cover private data, such as network names, passwords, addresses and the serial number.

## Login

![Login page](images/login.png)

## Router status

![Router status: connected devices, both Wi-Fi bands, router model and version](images/router-status.png)

## Common settings

### Wi-Fi settings

![Wi-Fi settings](images/wifi-settings.png)

### Internet settings

Connected with PPPoE, with port 1 as the WAN port.

![Internet settings](images/internet-settings.png)

### Switch work mode

The dialog offers router mode, wireless repeater and wired repeater.

![Internet settings with the Switch work mode dialog open](images/switch-work-mode.png)

### Security center

![Security center](images/security-center.png)

### LAN settings

![LAN settings](images/lan-settings.png)

### System settings

![System settings: current version 1.0.111, update check, upload log, factory reset, backup and restore, plugin installation, time zone settings](images/system-settings.png)

### Manual update

The dialog says "Only firmware signed by Xiaomi is accepted here."

![System settings with the Manual update dialog open](images/manual-update.png)

## Advanced settings

### Smart QoS

The page that "Advanced settings" in the top bar opens.

![Smart QoS](images/smart-qos.png)

### DDNS

![DDNS](images/ddns.png)

### Port forwarding

![Port forwarding](images/port-forwarding.png)

### VPN

![VPN](images/vpn.png)

### DNS over HTTPS

Switch on, "Status: On and working".

![DNS over HTTPS, on and working](images/doh-on.png)

The resolver list open: Cloudflare, Cloudflare Security (blocks malware), Quad9 (blocks malware), Google, AdGuard (blocks ads and trackers), Custom.

![DNS over HTTPS, resolver list open](images/doh-resolvers.png)

Switch off, "Status: Off". This is the state after a factory reset. This one was captured in the [emulator](../tools/emulator/README.md), so its footer shows "MAC address: NULL".

![DNS over HTTPS, off](images/doh-off.png)

### Custom ports

![Custom ports](images/custom-ports.png)
