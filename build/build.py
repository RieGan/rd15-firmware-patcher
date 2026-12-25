#!/usr/bin/env python3
"""Patch a stock Xiaomi RD15 firmware: English UI, no cloud, no auto-update, SSH, DNS over HTTPS.

  build.py [--accept-baseline] <firmware.bin>

Writes out/<version>/{root.ubi,SHA256SUMS}. Any mismatch with what the patches
expect stops the build before root.ubi is written.
"""
import argparse, base64, hashlib, io, json, os, re, shutil, struct, subprocess, sys, tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
TOOLS = os.path.join(PROJ, 'work/tools/usr/bin')
VENV = os.path.join(PROJ, 'work/venv/bin')
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import strings  # noqa: E402  (build/strings.py)

MODEL = 85
LEB = 126976
MAX_ROOTFS = 205 * LEB          # slot minus kernel volume and bad-block reserve
ROOT_PASSWORD = 'root'
DISPLAY_NAME = 'Xiaomi Router BE3600 2.5G'
BLOCKED = 'api log s app stun broker htp'.split()  # htp: Xiaomi's HTTP fallback for NTP


class Abort(Exception):
    pass


def need(ok, msg):
    if not ok:
        raise Abort(msg)


def run(*cmd, **kw):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **kw)
    need(r.returncode == 0, '%s failed:\n%s' % (' '.join(cmd[:3]), r.stdout.decode('utf8', 'replace')))
    return r.stdout


def sha256(b):
    return hashlib.sha256(b).hexdigest()


# ---- 1. extract ----------------------------------------------------------

def parse_container(fw, tmp):
    """Verify the Xiaomi signature and return {name: data}."""
    need(fw[:4] == b'HDR1', 'not a Xiaomi HDR1 firmware')
    sign, = struct.unpack_from('<I', fw, 4)
    need(sign + 16 + 256 <= len(fw) and struct.unpack_from('<I', fw, sign)[0] == 256, 'no RSA signature')
    sig, body = os.path.join(tmp, 'sig'), os.path.join(tmp, 'body')
    with open(sig, 'wb') as f:
        f.write(fw[sign + 16:sign + 272])
    with open(body, 'wb') as f:
        f.write(memoryview(fw)[12:sign])
    r = subprocess.run(['openssl', 'dgst', '-sha256', '-verify', os.path.join(HERE, 'xiaomi_public.pem'),
                        '-signature', sig, body], capture_output=True)
    need(r.returncode == 0, 'signature check failed: this file is not an unmodified Xiaomi release')
    model, = struct.unpack_from('<H', fw, 14)
    need(model == MODEL, 'firmware is for model %d, not RD15 (%d)' % (model, MODEL))
    parts = {}
    for off in struct.unpack_from('<8I', fw, 16):
        if not off:
            continue
        magic, = struct.unpack_from('<H', fw, off)
        size, = struct.unpack_from('<I', fw, off + 8)
        need(magic == 0xbabe and off + 48 + size <= sign, 'bad file table entry at %#x' % off)
        parts[fw[off + 16:off + 48].split(b'\0')[0].decode()] = fw[off + 48:off + 48 + size]
    need(set(parts) == {'xiaoqiang_version', 'root.ubi'}, 'unexpected payload: %s' % sorted(parts))
    return parts


def extract_volumes(ubi, tmp):
    """{image_seq, kernel, kernel_pebs, rootfs} from the stock UBI image."""
    src = os.path.join(tmp, 'stock.ubi')
    with open(src, 'wb') as f:
        f.write(ubi)
    info = run(VENV + '/ubireader_display_info', src).decode()
    seqs = re.findall(r'Image Sequence Num: (\d+)', info)
    need(len(seqs) == 1, 'expected one UBI image, got %s' % seqs)
    vols = {}
    for part in re.split(r'\n\s*Volume: ', info)[1:]:
        name = part.split()[0]
        vols[name] = (re.search(r"vol_type: '(\w+)'", part)[1], int(re.search(r'reserved_pebs: (\d+)', part)[1]),
                      int(re.search(r'Vol ID: (\d+)', part)[1]))
    need({n: (v[0], v[2]) for n, v in vols.items()} == {'kernel': ('static', 0), 'ubi_rootfs': ('dynamic', 1)},
         'unexpected UBI volumes: %s' % vols)
    out = os.path.join(tmp, 'vols')
    run(VENV + '/ubireader_extract_images', '-o', out, src)
    d = os.path.join(out, 'stock.ubi')
    path = lambda n: os.path.join(d, 'img-%s_vol-%s.ubifs' % (seqs[0], n))
    return {'seq': seqs[0], 'kernel': path('kernel'), 'kernel_pebs': vols['kernel'][1], 'rootfs': path('ubi_rootfs')}


def unsquash(image, dest):
    if os.path.lexists(dest):
        run('chmod', '-R', 'u+rwX', dest)
        shutil.rmtree(dest)
    run(TOOLS + '/unsquashfs', '-no-progress', '-no-exit-code', '-d', dest, image, umask=0)  # keep stock modes
    console = os.path.join(dest, 'dev/console')
    if os.path.lexists(console):
        os.remove(console)


HOST = re.compile(rb'(?<![\w.-])(?:[a-z0-9-]+\.)+(?:miwifi|mi|xiaomi)\.com(?![\w-])', re.I)


def inventory(root):
    """Everything that can start a program or name a Xiaomi host."""
    ls = lambda d: sorted(os.listdir(os.path.join(root, d)))
    tree = lambda d: [os.path.relpath(os.path.join(a, f), root)
                      for a, _, fs in os.walk(os.path.join(root, d)) for f in fs]
    inv = {
        'rc.d': ls('etc/rc.d'),
        'init.d': ls('etc/init.d'),
        'cron': [l for l in strings.read(root + '/etc/crontabs/root').decode().splitlines() if l.strip()],
        'hooks': sum(map(tree, ('etc/hotplug.d', 'etc/wan_check', 'etc/traffic.d', 'lib/config_post_ota')), []),
        'executables': ['%s/%s' % (d, f) for d in ('bin', 'sbin', 'usr/bin', 'usr/sbin') for f in ls(d)],
    }
    hosts = set()
    for p, _ in strings.files(root):
        b = strings.read(p)
        if b[:8] == strings.MAGIC:
            b = b'\n'.join(strings.walk(b, lambda v: v)[1])
        hosts.update(h.decode().lower() for h in HOST.findall(b))
    inv['hosts'] = hosts
    return {k: sorted(set(v)) for k, v in inv.items()}


def review_gate(root, accept):
    path = os.path.join(HERE, 'baseline.json')
    base = strings.load(path) if os.path.exists(path) else {}
    inv = inventory(root)
    new = {k: sorted(set(v) - set(base.get(k, []))) for k, v in inv.items()}
    new = {k: v for k, v in new.items() if v}
    if not new:
        return
    lines = ['  %-12s %s' % (k, x) for k, v in new.items() for x in v]
    if accept:
        strings.dump({k: sorted(set(v) | set(base.get(k, []))) for k, v in inv.items()}, path)
        print('baseline: recorded %d entries' % len(lines))
        return
    raise Abort('entries not in baseline.json. Check that none is a new tracker or updater, '
                'then rerun with --accept-baseline:\n' + '\n'.join(lines))


# ---- 4. system changes ---------------------------------------------------

STUB = '''#!/bin/sh /etc/rc.common
# Cloud service removed in this build; callers still expect the script.
start() { return 0; }
stop() { return 0; }
restart() { return 0; }
reload() { return 0; }
'''

MATOOL = '''#!/bin/sh
# Cloud client removed in this build.
case "$2" in api_call*) echo '{"code":3029}' ;; esac
exit 0
'''

MIGRATE = '''#!/bin/sh
# Runs once per custom build: update settings persisted by an earlier ROM.
sed -i -e '/sp_check\\.sh/d' -e '/otapredownload/d' -e '/\\/etc\\/periodic/d' /etc/crontabs/root
uci set luci.main.lang=en
uci -q delete luci.languages.zh_cn
uci -q delete luci.languages.zh_hk
uci -q delete luci.languages.zh_tw
uci set luci.languages.en=English
uci commit luci
uci set misc.hardware.displayName='%s'
uci commit misc
uci set otapred.settings.auto=0
uci set otapred.settings.plugin=0
uci commit otapred
exit 0
''' % DISPLAY_NAME

NET_DIAGNOSIS = ('netDiagnosis:function(){var t=this;fetch("/cgi-bin/luci/api/xqsystem/init_info")'
                 '.then(function(r){return r.json()}).then(function(s){t.status=1==s.connect?1:0})'
                 '.catch(function(){t.status=0})}')

UPGRADE_CHECK = '''$.sub( 'upgrade:check', function() {
    $( '#upgradeinfo' ).html( 'Current version <em class="em"><%=romVersion%></em>. Automatic updates are off in this build.' );
    $( '.hasnewver' ).hide();
});
'''

VIEW = 'usr/lib/lua/luci/view/web/'

DELETE = '''
etc/uci-defaults/luci-i18n-chinese etc/uci-defaults/luci-i18n-hongkong etc/uci-defaults/luci-i18n-taiwan
etc/rc.d/S49messagingagent.sh etc/rc.d/S90miio_client etc/rc.d/S97pluginmanager
usr/bin/messagingagent usr/bin/mald usr/bin/miio_client usr/bin/miio_client_helper_nomqtt.sh
usr/bin/miio_proxy usr/bin/miio_bind.sh usr/bin/miio_bind_demon.sh
usr/sbin/sp_upload usr/sbin/sp_check.sh usr/sbin/sp_file.lua usr/sbin/doStatPoints usr/sbin/otapredownload
usr/sbin/check-new-firmware usr/sbin/syslog_upload.lua usr/sbin/logupload.lua usr/sbin/pluginmanager
etc/hotplug.d/ntp/10-miio-ntp.sh
etc/wan_check/conned.d/49-ma-conned.sh etc/wan_check/conned.d/check-upgrade etc/wan_check/conned.d/upcrash.sh
etc/wan_check/disconn.d/sp_disconn.sh
etc/traffic.d/device/10-ma_device_disassoc.sh etc/traffic.d/device/20-miio_spec.sh
etc/periodic etc/sp_lib
lib/config_post_ota/sp_lib_post_ota.sh lib/config_post_ota/statpoints_post_ota.sh
lib/config_post_ota/messagingagent_broker_update.sh
etc/syslog-ng.d/local.conf etc/syslog-ng.d/sppri.conf etc/syslog-ng.d/sprom.conf etc/syslog-ng.d/spweb.conf
etc/logrotate.d/sp_log etc/logrotate.d/stat_points
www/js/miwifi-monitor.js
www/xiaoqiang/web/img/zh_cn www/xiaoqiang/web/img/zh_hk www/xiaoqiang/web/img/zh_tw www/xiaoqiang/web/img/ko_kr
www/xiaoqiang/web/img/bg_login_tit.png www/xiaoqiang/web/img/guide_finish_appshow.png
www/xiaoqiang/web/img/guide_pppoecatching.gif www/xiaoqiang/web/img/logo_webinitrdr.png
'''.split() + [VIEW + 'inc/privacy%s.htm' % x for x in ('', '_HK', '_KR', '_TW', '_US', '_US_inter')]


class Tree:
    """Edits with exact expectations; any surprise aborts the build."""

    def __init__(self, root):
        self.root = root

    def path(self, rel):
        return os.path.join(self.root, rel)

    def read(self, rel):
        need(os.path.isfile(self.path(rel)), '%s: missing' % rel)
        return strings.read(self.path(rel)).decode('utf8')

    def write(self, rel, text, mode=None):
        p = self.path(rel)
        with open(p, 'w', encoding='utf8', newline='') as f:
            f.write(text)
        if mode is not None:
            os.chmod(p, mode)

    def rm(self, rel):
        p = self.path(rel)
        need(os.path.lexists(p), '%s: expected to exist (to delete it)' % rel)
        shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.remove(p)

    def sub(self, rel, old, new, count=1):
        s = self.read(rel)
        n = s.count(old)
        need(n == count, '%s: expected %d x %r, found %d' % (rel, count, old[:70], n))
        self.write(rel, s.replace(old, new))

    def resub(self, rel, pattern, new, count=1):
        s, n = re.subn(pattern, lambda m: new, self.read(rel), flags=re.S | re.M)
        need(n == count, '%s: expected %d x /%s/, found %d' % (rel, count, pattern[:70], n))
        self.write(rel, s)

    def stub(self, rel, text):
        need(os.path.isfile(self.path(rel)), '%s: expected to exist (to replace it)' % rel)
        self.write(rel, text, 0o755)

    def create(self, rel, text, mode):
        need(not os.path.lexists(self.path(rel)), '%s: already exists' % rel)
        self.write(rel, text, mode)


def patch_system(t, version):
    for f in DELETE:
        t.rm(f)
    lmo = [f for f in os.listdir(t.path('usr/lib/lua/luci/i18n')) if f.endswith('.lmo')]
    need(lmo, 'usr/lib/lua/luci/i18n: no .lmo catalogs')
    for f in lmo:
        t.rm('usr/lib/lua/luci/i18n/' + f)

    # language defaults
    t.sub('etc/config/luci', '\toption lang zh_cn\n', '\toption lang en\n')
    t.sub('etc/config/luci', 'config internal languages\n', "config internal languages\n\toption en 'English'\n")
    t.resub('etc/config/misc', r"^\toption displayName '[^'\n]*'$", "\toption displayName '%s'" % DISPLAY_NAME)
    t.sub(VIEW + 'inc/head.htm', 'lang="zh"', 'lang="en"', 4)

    # SSH
    t.sub('etc/init.d/dropbear', '''\t# 稳定版不能打开ssh服务
\tflg_ssh=`nvram get ssh_en`
\tchannel=`/sbin/uci get /usr/share/xiaoqiang/xiaoqiang_version.version.CHANNEL`
\tif [ "$flg_ssh" != "1" -o "$channel" = "release" ]; then
\t\treturn 0
\tfi

''', '')
    need(os.path.islink(t.path('etc/rc.d/S19dropbear')), 'etc/rc.d/S19dropbear: missing')
    t.resub('lib/preinit/00_preinit.conf', r'(?<=^pi_preinit_mount_dir="config datacenterconfig smartcontroller '
            r'parentalctl smartvpn ppp crontabs mipctl)"$', ' dropbear"')
    pw = run('openssl', 'passwd', '-1', '-salt', 'rd15root', ROOT_PASSWORD).decode().strip()
    t.resub('etc/shadow', r'(?<=^root:)[^:\n]+(?=:)', pw)
    t.sub('etc/init.d/system', '''set_user(){
	local inited=$(uci -q get xiaoqiang.common.INITTED)
	[ "$inited" != "YES" ] && {
		local init_pwd=`mkxqimage -I`
		[ -n "$init_pwd" ] && {
			(echo $init_pwd; sleep 1; echo $init_pwd) | passwd root
		}
	}
}

''', '')
    t.sub('etc/init.d/system', '\n\n\tset_user\n', '\n')

    # cloud agents and telemetry
    for f in ('messagingagent.sh', 'miio_client', 'pluginmanager'):
        t.stub('etc/init.d/' + f, STUB)
    t.sub('etc/init.d/key_services_boot_check', "KEYSRVLIST='boot messagingagent.sh dnsmasq", "KEYSRVLIST='boot dnsmasq", 2)
    t.stub('usr/bin/matool', MATOOL)
    t.stub('usr/bin/sp_log_info.sh', '#!/bin/sh\nexit 0\n')
    t.resub('usr/sbin/upcrash', r'^upload_crash_log\(\) \{\n.*?^\}\n\n', '')
    t.sub('usr/sbin/upcrash', 'upload_crash_log\n\n', '')
    cron = 'etc/crontabs/root'
    t.sub(cron, '*/5 * * * * command -v sp_check.sh >/dev/null && sp_check.sh\n', '')
    t.sub(cron, '1 3,4,5 * * * /usr/sbin/otapredownload >/dev/null 2>&1\n', '')
    t.resub(cron, r'^[^\n]* run-parts -a (?:1min|10min|hourly|daily) /etc/periodic(?:\n|\Z)', '', 4)
    hosts = t.read('etc/hosts')
    t.write('etc/hosts', hosts.rstrip('\n') + '\n\n255.255.255.255 %s\n' % ' '.join(h + '.miwifi.com' for h in BLOCKED))

    # automatic updates
    t.sub('etc/config/otapred', '\toption enabled 1\n', "\toption enabled 1\n\toption auto '0'\n\toption plugin '0'\n")
    t.sub('etc/config/vas', "option on 'uci set otapred.settings.auto=1; uci commit otapred'",
          "option on 'uci set otapred.settings.auto=0; uci commit otapred'")
    t.resub(VIEW + 'inc/sysinfo.js.htm', r"^\$\.sub\( 'upgrade:check', function\(\) \{\n.*?^\}\);\n", UPGRADE_CHECK)
    need('check_rom_update' not in t.read(VIEW + 'inc/sysinfo.js.htm'), 'sysinfo.js.htm: still checks for updates')

    # web beacons
    g = VIEW + 'inc/g.js.htm'
    t.resub(g, r'^<script src="/js/miwifi-monitor\.js"></script>\n<script>\n(?:(?!</script>).)*?MIWIFI_MONITOR'
            r'(?:(?!</script>).)*</script>\n', '')
    t.resub(g, r'^local (?:apiServerDomain|trackUrl|clickUrl) = [^\n]*\n', '', 3)
    need(not re.search('apiServerDomain|trackUrl|clickUrl|MIWIFI_MONITOR', t.read(g)), g + ': beacon code left')
    js = [f for f in sorted(os.listdir(t.path('www/static/js'))) if 'rom_network_detection' in t.read('www/static/js/' + f)]
    need(len(js) == 1, 'www/static/js: expected one rom_network_detection user, found %s' % js)
    t.sub('www/static/js/' + js[0], 'netDiagnosis:function(){var t=this,s={url:window.location.protocol+'
          '"//api.miwifi.com/data2/rom_network_detection?callback=_jsonCallBack",fail:function(){t.times>=2?t.status=0:'
          '(t.times++,t.netDiagnosis())}};this.axios.getNettb(s).then(function(s){s&&0==s.code?t.status=1:t.status=0})'
          '.catch(function(){})}', NET_DIAGNOSIS)

    # migration of persisted settings
    h = hashlib.sha256()
    for f in own_files():
        h.update(strings.read(f))
    t.create('etc/custom_rom_id', 'rd15-%s-%s\n' % (version, h.hexdigest()[:12]), 0o644)
    t.sub('lib/preinit/90_mount_bind_etc', '\n\tprepare_data_dir\n', '''
	prepare_data_dir
	local rom_id="$(cat /etc/custom_rom_id)"
	[ "$(cat /data/etc/custom_rom_id 2>/dev/null)" = "$rom_id" ] || flg_ota=1
	echo "$rom_id" > /data/etc/custom_rom_id
''')
    t.create('lib/config_post_ota/zz_custom_rom.sh', MIGRATE, 0o755)


# ---- 4b. DNS over HTTPS --------------------------------------------------

FILES = os.path.join(HERE, 'files')     # new files, laid out like the rootfs
VENDOR = os.path.join(HERE, 'vendor')
DOH_IPK = 'https-dns-proxy_2021-11-22-3_arm_cortex-a7_neon-vfpv4.ipk'
DOH_SHA256 = '9239b23e0de4c186c0c0ca941dfee077a40340bc56a58598e1130beb41feb4f2'
DOH_LIBS = 'libcares.so.2 libcurl.so.4 libev.so.4 libgcc_s.so.1'.split()


def own_files():
    """Everything that decides what the build adds, for the build id."""
    return ([os.path.join(HERE, f) for f in ('en.json', 'strings.py', 'build.py')]
            + sorted(os.path.join(d, f) for top in (FILES, VENDOR) for d, _, fs in os.walk(top) for f in fs))


def patch_doh(t):
    ipk = strings.read(os.path.join(VENDOR, DOH_IPK))
    need(sha256(ipk) == DOH_SHA256, DOH_IPK + ': wrong checksum')
    with tarfile.open(fileobj=io.BytesIO(ipk)) as outer:
        data = outer.extractfile('./data.tar.gz').read()
    with tarfile.open(fileobj=io.BytesIO(data)) as inner:
        proxy = inner.extractfile('./usr/sbin/https-dns-proxy').read()
    for lib in DOH_LIBS:
        need(any(os.path.exists(t.path(d + lib)) for d in ('lib/', 'usr/lib/')), lib + ': missing, needed by https-dns-proxy')
    need(os.path.isfile(t.path('etc/ssl/certs/ca-certificates.crt')), 'ca-certificates.crt: missing')
    need(re.search('^nobody:', t.read('etc/passwd'), re.M) and re.search('^nogroup:', t.read('etc/group'), re.M),
         'user nobody or group nogroup: missing')
    dest = t.path('usr/sbin/https-dns-proxy')
    need(not os.path.lexists(dest), 'usr/sbin/https-dns-proxy: already exists')
    with open(dest, 'wb') as f:
        f.write(proxy)
    os.chmod(dest, 0o755)

    share = t.path('usr/share/doh')
    need(not os.path.lexists(share), 'usr/share/doh: already exists')
    os.mkdir(share)
    os.chmod(share, 0o755)
    for d, _, fs in os.walk(FILES):
        for f in fs:
            rel = os.path.relpath(os.path.join(d, f), FILES)
            t.create(rel, strings.read(os.path.join(d, f)).decode('utf8'), 0o755 if rel.startswith('etc/init.d/') else 0o644)
    link = t.path('etc/rc.d/S21doh')
    need(not os.path.lexists(link), 'etc/rc.d/S21doh: already exists')
    os.symlink('../init.d/doh', link)

    t.sub('etc/init.d/dnsmasq', '\tmv -f $HOSTFILE_TMP $HOSTFILE\n', """\tmv -f $HOSTFILE_TMP $HOSTFILE

\t. /lib/functions/doh.sh
\tdoh_dnsmasq_conf "$dnsmasqconfdir"
""")
    vpn = """                        <span><%:VPN%></span>
                    </a>
                </li>
"""
    t.sub(VIEW + 'inc/header.htm', vpn, vpn + """                <li <%if string.find(REQUEST_URI, "/doh") then%>class="active"<%end%>>
                    <a href="<%=luci.dispatcher.build_url("web", "prosetting", "doh")%>">
                        <i class="ico ico-2"></i>
                        <span>DNS over HTTPS</span>
                    </a>
                </li>
""")


# ---- 3. text -------------------------------------------------------------

PUNCT = {'：': ': ', '（': ' (', '）': ')', '，': ', ', '。': '.', '、': ', '}


def patch_text(root, out):
    en = strings.load(os.path.join(HERE, 'en.json'))
    keys = strings.extract(root)
    missing, bad = strings.check(keys, en)
    report = os.path.join(out, 'untranslated.json')
    if os.path.exists(report):
        os.remove(report)
    if missing:
        strings.dump([{'zh': k, 'files': keys[k]} for k in missing], report)
        raise Abort('%d strings missing from en.json, listed in %s' % (len(missing), report))
    need(not bad, 'bad translations:\n' + '\n'.join('  %r: %s' % (k, '; '.join(p)) for k, p in bad.items()))
    changed = strings.apply(root, en)
    # full-width punctuation that stood between translated fragments
    for p, r in strings.files(root):
        if not (r.startswith('usr/lib/lua/luci/view/') or r.startswith('www/static/js/')):
            continue
        s = strings.text_kind(strings.read(p))
        if not s or not re.search('[%s]' % ''.join(PUNCT), s):
            continue
        m = strings.comment_mask(s, '/' + r)
        t = ''.join('\n' if m[i] else c for i, c in enumerate(s))
        n = list(s)
        for x in strings.SEG.finditer(t):
            if len(x[0]) <= 60:
                for i in range(*x.span()):
                    n[i] = PUNCT.get(n[i], n[i])
        n = ''.join(n)
        if n != s:
            with open(p, 'w', encoding='utf8', newline='') as f:
                f.write(n)
    left = strings.extract(root)
    need(not left, 'Chinese text left after translation: %s' % list(left)[:5])
    print('text: %d strings in %d files' % (len(keys), len(changed)))


# ---- 5. images -----------------------------------------------------------

ANY, OLD, MODEM = 'Any port', 'Old router', 'Modem or wall port'
REDMI, XIAOMI = 'Redmi router', 'Xiaomi router'
IMAGES = {  # name: (stock sha256, [(x0, y0, x1, y1, label)])
    'error_tip1': ('c0e1558efca98c85c45986343f852e540e5d3bcc3018ec182077d70b6192fd92',
                   [(44, 518, 290, 551, MODEM), (542, 518, 719, 551, XIAOMI)]),
    'error_tip_redmi': ('948eb67e6d90d457d4d8d7aaf7e2413e7e4bc4c9f302689b8a47f4d9f0114636',
                        [(33, 510, 279, 543, MODEM), (512, 510, 728, 543, REDMI)]),
    'error_tip_cpe': ('d8cf126e1b56932136f3155cb910835353e575976d6bc8f67dd64aeec51c894b',
                      [(623, 379, 714, 400, ANY)]),
    'img_networkport': ('2765b89eaf9b5af5835c90a572602244f99af2fa5c7d7c5cc4fa2d6b2b338591',
                        [(429, 236, 497, 254, ANY)]),
    'redmiWanlan': ('8cf24746605ded06a0ff0907f385f51c76d59e14373267bc3e1980ef51673e32',
                    [(544, 388, 657, 416, ANY), (99, 504, 237, 536, OLD), (522, 504, 738, 536, REDMI)]),
    'redmiWanlanError': ('03d644d38c87ba203903dd7365d59b782a02d771ae3e773c45ed86d6e3b49e32',
                         [(549, 386, 662, 414, ANY), (99, 502, 237, 536, OLD), (523, 502, 739, 536, REDMI)]),
    'router2_rm2100': ('a3689fc3bb7a1fefd3be6e8acde1fb0a0984d7e2bbd1dc3900684c02b47d0448',
                       [(99, 504, 237, 536, OLD), (522, 504, 738, 536, REDMI)]),
    'router3_rm2100': ('6dd683dba6a91aeb13cfa203e3e82695ca137057418bfbb548a5a07bfd948fa3',
                       [(99, 504, 237, 536, OLD), (522, 504, 738, 536, REDMI)]),
    'xiaomiWanlan': ('83dd92debfd45cbef081dbbce8c3b374974efc03cd7118407653223caa73a7a1',
                     [(544, 388, 657, 416, ANY), (99, 503, 237, 537, OLD), (542, 503, 719, 537, XIAOMI)]),
    'xiaomiWanlanError': ('853f52bd221d7ede65676e3f11be27381f4a4259ce588daf7074147ece4a82ca',
                          [(549, 386, 662, 414, ANY), (99, 504, 237, 536, OLD), (541, 504, 718, 536, XIAOMI)]),
}


# the same kind of picture, embedded as data URIs in www/static/css: {decoded sha256: boxes}
EMBEDDED = {
    'c2022c4b818fb61c9252694fc9ee951241dabdca2cfead41c566fa74dd97591f': [(99, 503, 238, 537, OLD), (541, 503, 719, 537, XIAOMI)],
    '7d413c87114e6f7be09c4b21c5a966715f4c4f96cbbc0e5bc02f983310d3570d': [(99, 503, 238, 537, OLD), (541, 503, 719, 537, XIAOMI)],
    '43a372507075307ed3b54b64abb4426554838d1400636e75bf3fdec1b4516d0f': [(139, 452, 277, 484, OLD)],
}


def relabel(png, boxes, name):
    """Replace the text in each box of a PNG; returns the new PNG."""
    w, h = map(int, run('magick', 'identify', '-format', '%w %h', 'png:-', input=png).split())
    px = run('magick', 'png:-', '-depth', '8', 'rgba:-', input=png)
    need(len(px) == w * h * 4, '%s: unexpected pixel data' % name)
    args = ['magick', 'png:-', '-alpha', 'set']
    draw = []
    for x0, y0, x1, y1, label in boxes:
        # the most opaque pixel in the box is the text colour without anti-aliasing
        r, g, b, a = max((px[(y * w + x) * 4:(y * w + x) * 4 + 4] for y in range(y0, min(y1, h)) for x in range(x0, x1)),
                         key=lambda c: c[3])
        a0, b0, a1, b1 = max(x0 - 3, 0), max(y0 - 3, 0), min(x1 + 3, w), min(y1 + 3, h)
        args += ['(', '-size', '%dx%d' % (a1 - a0, b1 - b0), 'xc:black', ')',
                 '-geometry', '+%d+%d' % (a0, b0), '-compose', 'DstOut', '-composite']
        # label: fits ascent + descent into the height, so allow more than the stock glyph height
        grow = min((y1 - y0) * 3 // 20, h - y1, y0)
        cx, bh = (x0 + x1) / 2, y1 - y0 + 2 * grow
        bw = int(2 * min(cx, w - cx)) - 4
        draw += ['(', '-size', '%dx%d' % (bw, bh), '-background', 'none', '-fill', 'rgba(%d,%d,%d,%.4f)' % (r, g, b, a / 255),
                 '-font', 'DejaVu-Sans', '-gravity', 'center', 'label:' + label, ')',
                 '-gravity', 'NorthWest', '-geometry', '+%d+%d' % (round(cx - bw / 2), y0 - grow), '-compose', 'Over', '-composite']
    out = run(*args, *draw, '-strip', '-define', 'png:exclude-chunks=date,time', 'PNG32:-', input=png)
    need(run('magick', 'identify', '-format', '%w %h', 'png:-', input=out).split() == [b'%d' % w, b'%d' % h], name + ': size changed')
    return out


def patch_images(t):
    web = t.path('www/xiaoqiang/web/img/')
    need(os.path.isfile(web + 'newguide.png'), 'newguide.png: missing')
    shutil.copyfile(web + 'en/newguide.png', web + 'newguide.png')
    d = t.path('www/static/img')
    for name, (want, boxes) in IMAGES.items():
        hit = [f for f in os.listdir(d) if f.split('.')[0] == name]
        need(len(hit) == 1, 'www/static/img: expected one %s.*, found %s' % (name, hit))
        p = os.path.join(d, hit[0])
        need(sha256(strings.read(p)) == want, '%s: image changed, check its label boxes' % hit[0])
        new = relabel(strings.read(p), boxes, hit[0])
        with open(p, 'wb') as f:
            f.write(new)

    seen = set()
    for f in sorted(os.listdir(t.path('www/static/css'))):
        def swap(m):
            png = base64.b64decode(m[1])
            boxes = EMBEDDED.get(sha256(png))
            if not boxes:
                return m[0]
            seen.add(sha256(png))
            return 'data:image/png;base64,' + base64.b64encode(relabel(png, boxes, f)).decode()
        rel = 'www/static/css/' + f
        old = t.read(rel)
        new = re.sub(r'data:image/png;base64,([A-Za-z0-9+/]+=*)', swap, old)
        if new != old:
            t.write(rel, new)
    need(seen == set(EMBEDDED), 'www/static/css: embedded pictures changed: %s' % sorted(set(EMBEDDED) - seen))

    # welcome logo: one SVG path holding "MiWiFi" and, below it, a Chinese line drawn as outlines
    logo = re.compile(r'(\w)\("path",\{attrs:\{d:"([^"]+)",id:"Combined-Shape",fill:"(url\(#linearGradient-1\))"\}\}\)')

    def welcome(m):
        parts = re.findall(r'M[^M]*', m[2])
        top = [float(re.match(r'M\s*[\d.]+[ ,]+([\d.]+)', x)[1]) for x in parts]
        keep = [x for x, y in zip(parts, top) if y < 180]
        need(len(parts) == 51 and len(keep) == 9, 'welcome logo: outline changed')
        return ('%s("path",{attrs:{d:"%s",id:"Combined-Shape",fill:"%s"}}),%s("text",{attrs:{x:"270",y:"220",'
                '"text-anchor":"middle","font-size":"38","font-family":"sans-serif",fill:"#5FC4FF"},'
                'domProps:{textContent:"Welcome to Xiaomi Router"}})' % (m[1], ''.join(keep), m[3], m[1]))
    hits = 0
    for f in sorted(os.listdir(t.path('www/static/js'))):
        rel = 'www/static/js/' + f
        new, n = logo.subn(welcome, t.read(rel))
        if n:
            t.write(rel, new)
            hits += n
    need(hits == 2, 'www/static/js: expected 2 welcome logos, found %d' % hits)


# ---- 6. pack -------------------------------------------------------------

def pack(root, out, vols, buildts):
    sq = os.path.join(out, 'rootfs.sqsh')
    run(TOOLS + '/mksquashfs', root, sq, '-comp', 'xz', '-b', '256k', '-no-xattrs', '-all-root', '-noappend',
        '-no-progress', '-mkfs-time', buildts, '-p', 'dev/console c 600 0 0 5 1')
    size = os.path.getsize(sq)
    size += -size % LEB
    need(size <= MAX_ROOTFS, 'rootfs is %d bytes, limit %d' % (size, MAX_ROOTFS))
    os.truncate(sq, size)
    ini = os.path.join(out, 'ubi.ini')
    with open(ini, 'w') as f:
        f.write('[kernel]\nmode=ubi\nimage=%s\nvol_id=0\nvol_type=static\nvol_name=kernel\nvol_size=%d\n\n'
                '[rootfs]\nmode=ubi\nimage=%s\nvol_id=1\nvol_type=dynamic\nvol_name=ubi_rootfs\n'
                % (vols['kernel'], vols['kernel_pebs'] * LEB, sq))
    tmp = os.path.join(out, 'root.ubi.tmp')
    run(TOOLS + '/ubinize', '-m', '2048', '-p', '128KiB', '-s', '2048', '-Q', vols['seq'], '-o', tmp, ini)
    with open(os.path.join(out, 'SHA256SUMS'), 'w') as f:
        f.write('%s  root.ubi\n' % sha256(strings.read(tmp)))
    os.rename(tmp, os.path.join(out, 'root.ubi'))
    print('rootfs: %d of %d LEBs' % (size // LEB, MAX_ROOTFS // LEB))


def build(firmware, accept):
    tmp = os.path.join(PROJ, 'out', '.tmp')
    shutil.rmtree(tmp, ignore_errors=True)
    os.makedirs(tmp)
    parts = parse_container(strings.read(firmware), tmp)
    opts = dict(re.findall(r"option (\w+) '([^']*)'", parts['xiaoqiang_version'].decode()))
    version = opts['ROM']
    need(re.fullmatch(r'\d+(\.\d+)+', version), 'odd ROM version %r' % version)
    out = os.path.join(PROJ, 'out', version)
    os.makedirs(out, exist_ok=True)
    for f in ('root.ubi', 'SHA256SUMS'):
        if os.path.exists(os.path.join(out, f)):
            os.remove(os.path.join(out, f))
    print('firmware: RD15 %s, Xiaomi signature valid' % version)
    vols = extract_volumes(parts['root.ubi'], tmp)
    root = os.path.join(out, 'rootfs')
    unsquash(vols['rootfs'], root)
    review_gate(root, accept)
    t = Tree(root)
    patch_system(t, version)
    patch_doh(t)
    patch_text(root, out)
    patch_images(t)
    pack(root, out, vols, opts['BUILDTS'])
    shutil.rmtree(tmp)
    print('done: ' + os.path.join(out, 'root.ubi'))


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('--accept-baseline', action='store_true', help='record new baseline entries after reviewing them')
    a.add_argument('firmware')
    a = a.parse_args()
    try:
        build(a.firmware, a.accept_baseline)
    except (Abort, AssertionError, ValueError) as e:
        sys.exit('ABORT: %s' % e)


if __name__ == '__main__':
    main()
