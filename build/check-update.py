#!/usr/bin/env python3
"""Report whether a newer RD15 release exists. Downloads nothing.

Exit codes: 0 up to date or unknown, 10 new version, 1 error.
The feed is unofficial; build.py checks Xiaomi's signature on the download.
"""
import glob, os, re, sys, urllib.request
import xml.etree.ElementTree as ET

FEED = 'https://xmfirmwareupdater.com/rss/routers.xml'
PAGE = 'https://xmfirmwareupdater.com/routers/rd15'
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'out')


def ver(s):
    return tuple(map(int, s.split('.')))


def main(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'rd15-check-update'})
    with urllib.request.urlopen(req, timeout=30) as r:
        feed = ET.fromstring(r.read())
    found = []
    for item in feed.iter('item'):
        link = item.findtext('link') or ''
        m = re.search(r'/routers/rd15/stable/(\d+(?:\.\d+)+)', link)
        if m and '(China)' in (item.findtext('title') or ''):
            found.append((ver(m[1]), m[1], item.findtext('pubDate') or '', link))
    built = [os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(OUT, '*', 'root.ubi'))]
    built = [v for v in built if re.fullmatch(r'\d+(\.\d+)+', v)]
    if not found:
        print('No recent RD15 release in the feed\n' + PAGE)
        return 0
    new = max(found)
    if built and new[0] <= max(map(ver, built)):
        print('Up to date: ' + max(built, key=ver))
        return 0
    print('New version %s\n%s\n%s' % new[1:])
    return 10


if __name__ == '__main__':
    try:
        sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else FEED))
    except (OSError, ET.ParseError, ValueError) as e:
        print('Update check failed: %s' % e, file=sys.stderr)
        sys.exit(1)
