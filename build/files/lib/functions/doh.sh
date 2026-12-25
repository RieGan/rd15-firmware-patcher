# DNS over HTTPS helpers, shared by /etc/init.d/doh and /etc/init.d/dnsmasq.

DOH_PORT=5053

# Set DOH_URL and DOH_BOOTSTRAP (plain DNS servers that only look up the
# resolver's own name). Fails when DoH is off.
doh_load() {
	local provider line
	[ "$(uci -q get doh.main.enabled)" = "1" ] || return 1
	provider="$(uci -q get doh.main.provider)"
	if [ "$provider" = "custom" ]; then
		DOH_URL="$(uci -q get doh.main.custom_url)"
		DOH_BOOTSTRAP="1.1.1.1,8.8.8.8"
		[ -n "$DOH_URL" ] && return 0
	fi
	line="$(grep "^$provider|" /usr/share/doh/providers)" || line="$(head -n 1 /usr/share/doh/providers)"
	DOH_BOOTSTRAP="${line##*|}"
	line="${line%|*}"
	DOH_URL="${line##*|}"
}

# doh_dnsmasq_conf <conf dir>: send all lookups to the proxy.
# There is no fallback to plain DNS. Time servers are the exception: the
# resolver's certificate cannot be checked until the clock is right.
doh_dnsmasq_conf() {
	local conf="$1/doh.conf" host ip
	rm -f "$conf"
	doh_load || return 0
	case "$(uci -q get xiaoqiang.common.NETMODE)" in
	wifiapmode|lanapmode|whc_re|agent) return 0 ;;
	esac
	/usr/sbin/check_accessInternet.sh init || return 0
	{
		echo "no-resolv"
		echo "server=127.0.0.1#$DOH_PORT"
		for host in $(uci -q get system.ntp.server); do
			case "$host" in
			*[!a-zA-Z0-9.-]*) continue ;;
			*[a-zA-Z]*) ;;
			*) continue ;;
			esac
			for ip in $(echo "$DOH_BOOTSTRAP" | tr ',' ' '); do
				echo "server=/$host/$ip"
			done
		done
	} > "$conf"
}
