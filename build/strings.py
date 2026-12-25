#!/usr/bin/env python3
"""Find, check and replace Chinese UI text in an unpacked RD15 rootfs.

  strings.py extract <rootfs>          write strings.json: [{id, zh, files}]
  strings.py check <rootfs> [en.json]  list missing keys and bad translations
"""
import collections, json, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
HAN = re.compile('[\u3400-\u9fff]')
SEG = re.compile('[^<>\'"`\\r\\n]+')
KEY = re.compile(r'<%[:_](.*?)%>', re.S)
MAGIC = b'\x1bFate/Z\x1b'
SKIP = ('usr/lib/opkg/',)


# ---- text files ----------------------------------------------------------

def text_kind(b):
    if b[:4] in (b'\x7fELF', b'\x1bFat', b'\x1bLua') or b'\0' in b:
        return None
    try:
        return b.decode('utf8')
    except UnicodeDecodeError:
        return None


def comment_mask(s, p):
    """bytearray marking comment characters (never rendered)."""
    m = bytearray(len(s))

    def mark(a, b):
        m[a:b] = b'\1' * (b - a)
    ext = p.rsplit('.', 1)[-1]
    if '/static/js/' in p:
        return m
    if ext in ('htm', 'html', 'js', 'css', 'xml'):
        for x in re.finditer(r'<%#.*?%>|<!--(?!\[if).*?-->|(?<![\w*/"\'])/\*.*?\*/', s, re.S):
            mark(*x.span())
        for x in re.finditer(r'(?m)(?<![:"\'\w\\])//[^\n]*', s):
            if not m[x.start()]:
                mark(*x.span())
        for x in re.finditer(r'<%-?(?![:_=#+])(.*?)%>', s, re.S):
            for y in re.finditer(r'(?s)--\[\[.*?\]\]|--[^\n]*', x[1]):
                mark(x.start(1) + y.start(), x.start(1) + y.end())
    else:
        for x in re.finditer(r'(?m)(^|\s|;)#[^\n]*', s):
            mark(*x.span())
        if s.startswith('#!') and 'lua' in s[:40]:
            for x in re.finditer(r'(?s)--\[\[.*?\]\]|--[^\n]*', s):
                mark(*x.span())
    return m


def segments(s, p):
    """yield (start, end, key)"""
    if not HAN.search(s):
        return
    m = comment_mask(s, p)
    taken = []
    for x in KEY.finditer(s):
        taken.append(x.span())
        if HAN.search(x[1]) and not m[x.start()]:
            yield x.start(1), x.end(1), x[1]
    b = bytearray(len(s))
    for a, e in taken:
        b[a:e] = b'\1' * (e - a)
    # blank out keys and comments, preserving offsets
    t = ''.join('\n' if (m[i] or b[i]) else c for i, c in enumerate(s)) if (any(m) or taken) else s
    for x in SEG.finditer(t):
        k = x[0]
        k2 = k.strip()
        if HAN.search(k2):
            o = x.start() + k.index(k2)
            yield o, o + len(k2), k2


# ---- Fate/Z Lua bytecode -------------------------------------------------

def walk(data, repl):
    """Re-encode a chunk, passing every constant string (bytes) through repl.
    Returns (new_bytes, constant_strings)."""
    assert data[:8] == MAGIC, 'not Fate/Z bytecode'
    out = bytearray(data[:16])
    found = []
    pos = 16

    def raw(n):
        nonlocal pos
        r = data[pos:pos + n]
        assert len(r) == n, 'truncated chunk'
        pos += n
        out.extend(r)
        return r

    def u32():
        return struct.unpack('<I', raw(4))[0]

    def string(fn=None):
        nonlocal pos
        n = struct.unpack_from('<I', data, pos)[0]
        k = (n * 13 + 55) & 255
        v = bytes(c ^ k for c in data[pos + 4:pos + 4 + n])
        assert len(v) == n and (n == 0 or v[-1] == 0), 'bad string'
        pos += 4 + n
        if fn and n:
            found.append(v[:-1])
            v = fn(v[:-1]) + b'\0'
        n = len(v)
        k = (n * 13 + 55) & 255
        out.extend(struct.pack('<I', n))
        out.extend(c ^ k for c in v)

    def func():
        raw(1); string(); raw(1); raw(4); raw(1); raw(4); raw(1)
        raw(4 * u32())
        for _ in range(u32()):
            t = raw(1)[0] - 3
            if t == 0:
                pass
            elif t == 1:
                raw(1)
            elif t == 3:
                raw(8)
            elif t == 4:
                string(repl)
            elif t == 9:
                raw(4)
            else:
                raise ValueError('unknown constant tag %d at %#x' % (t + 3, pos))
        for _ in range(u32()):
            func()
        raw(4 * u32())
        for _ in range(u32()):
            string(); raw(8)
        for _ in range(u32()):
            string()

    func()
    assert pos == len(data), 'trailing bytes'
    return bytes(out), found


# ---- whole tree ----------------------------------------------------------

def files(root):
    for d, ds, fs in os.walk(root):
        ds.sort()
        for f in sorted(fs):
            p = os.path.join(d, f)
            r = os.path.relpath(p, root)
            if os.path.isfile(p) and not os.path.islink(p) and not r.startswith(SKIP):
                yield p, r


def read(p):
    with open(p, 'rb') as f:
        return f.read()


def lua_key(v):
    try:
        s = v.decode('utf8')
    except UnicodeDecodeError:
        return None
    return s if HAN.search(s) else None


def extract(root):
    """{key: [files]}"""
    d = collections.defaultdict(set)
    for p, r in files(root):
        b = read(p)
        if b[:8] == MAGIC:
            for v in walk(b, lambda v: v)[1]:
                k = lua_key(v)
                if k:
                    d[k].add(r)
            continue
        s = text_kind(b)
        if s:
            for _, _, k in segments(s, '/' + r):
                d[k].add(r)
    return {k: sorted(v) for k, v in sorted(d.items())}


def apply(root, en):
    """Replace every key in place; returns the changed files."""
    changed = []

    def lua(v):
        k = lua_key(v)
        return en[k].encode() if k else v
    for p, r in files(root):
        b = read(p)
        if b[:8] == MAGIC:
            n = walk(b, lua)[0]
        else:
            s = text_kind(b)
            if not s:
                continue
            for a, e, k in sorted(segments(s, '/' + r), reverse=True):
                s = s[:a] + en[k] + s[e:]
            n = s.encode()
        if n != b:
            with open(p, 'r+b') as f:
                f.write(n)
                f.truncate()
            changed.append(r)
    return changed


# ---- dictionary checks ---------------------------------------------------

CJK = re.compile('[\u2e80-\u9fff\uac00-\ud7af\u1100-\u11ff\uf900-\ufaff\ufe30-\ufe4f\uff00-\uffef]')
TOKENS = re.compile(r'<%.*?%>|\$?\{[^{}]*\}|%[sdf%]|\\[nrt]|\\u[0-9a-f]{4}|&[a-z#0-9]+;', re.S)
DELIMS = '\n\'"`<>\\'


def problems(zh, en):
    if not isinstance(en, str) or not en.strip():
        return ['empty']
    r = []
    if CJK.search(en):
        r.append('CJK left: ' + ''.join(CJK.findall(en))[:20])
    a, b = (collections.Counter(TOKENS.findall(x)) for x in (zh, en))
    if a != b:
        r.append('placeholders differ: missing %s, extra %s' % (list((a - b).elements()), list((b - a).elements())))
    r += ['adds %r' % c for c in DELIMS if c in en and c not in zh]
    return r


def check(keys, en):
    """(missing keys, {key: [problems]}) for the keys in use."""
    missing = [k for k in keys if k not in en]
    bad = {k: p for k in keys if k in en for p in [problems(k, en[k])] if p}
    return missing, bad


def load(p):
    with open(p, encoding='utf8') as f:
        return json.load(f)


def dump(o, p):
    with open(p, 'w', encoding='utf8') as f:
        json.dump(o, f, ensure_ascii=False, indent=1)
        f.write('\n')


def main(a):
    if len(a) < 2 or a[0] not in ('extract', 'check'):
        sys.exit(__doc__)
    d = extract(a[1])
    if a[0] == 'extract':
        out = os.path.join(HERE, 'strings.json')
        dump([{'id': i, 'zh': k, 'files': f} for i, (k, f) in enumerate(d.items())], out)
        print('%d keys -> %s' % (len(d), out))
        return
    missing, bad = check(d, load(a[2] if len(a) > 2 else os.path.join(HERE, 'en.json')))
    for k in missing:
        print('MISSING  %r' % k)
    for k, p in bad.items():
        print('BAD      %r: %s' % (k, '; '.join(p)))
    print('%d keys, %d missing, %d bad' % (len(d), len(missing), len(bad)))
    sys.exit(bool(missing or bad))


if __name__ == '__main__':
    main(sys.argv[1:])
