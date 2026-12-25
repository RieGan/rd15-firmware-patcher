export PATH=/usr/sbin:/usr/bin:/sbin:/bin
echo nameserver 1.1.1.1 > /tmp/resolv.conf.auto; ubusd >/dev/null 2>&1 & sleep 1
uci set xiaoqiang.common.INITTED=YES; uci set xiaoqiang.common.CONFIGURED=YES; uci commit xiaoqiang
/etc/init.d/dnsmasq restart >/dev/null 2>&1
mkdir -p /var/log/nginx /var/lib/nginx; echo "include 'default-locations.conf';" > /etc/nginx/80-real-locations.conf
spawn-fcgi -a 127.0.0.1 -p 8920 -F 1 -- /usr/bin/fcgi-cgi -c 4
nginx -c /etc/nginx/nginx.conf -g 'daemon off;' &
sleep 2
# a session is bound to the client address the server sees: the host's own LAN address ($1) through pasta
lua -e 'local k=("b"):rep(32); require("luci.sauth").write(k,{user="admin",token=k,ltype="2",ip="'$1'",secret="x"})'
echo READY; while :; do sleep 5; done
