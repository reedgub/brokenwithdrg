"""Builds public/index.html from src/template.html, and the encrypted public/partners.html (see src/sealed.py).

Run from the repo root: python3 src/build.py
Inlines the logo paths (one colour, currentColor) and wraps the page in a full document.
"""
import json, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC, OUT = os.path.join(ROOT, 'src'), os.path.join(ROOT, 'public')

def path(f):
    p = re.search(r'<path[^>]*/>', open(os.path.join(SRC, 'brand', f)).read()).group(0)
    p = re.sub(r'\d+\.\d{3,}', lambda m: ('%.2f' % float(m.group(0))).rstrip('0').rstrip('.'), p)
    return re.sub(r'fill="[^"]*"', 'fill="currentColor"', p)

def head_extra(url, title, desc, private=False):
    meta = [
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">',
        '<meta name="theme-color" content="#0B0B0B">',
        '<link rel="canonical" href="%s">' % url,
        '<link rel="icon" href="/favicon.ico" sizes="any">',
        '<link rel="icon" type="image/png" sizes="32x32" href="/favicon-32x32.png">',
        '<link rel="apple-touch-icon" href="/apple-touch-icon.png">',
    ]
    if private:
        meta.append('<meta name="robots" content="noindex,nofollow">')
    else:
        meta += [
            '<meta property="og:type" content="website">',
            '<meta property="og:url" content="%s">' % url,
            '<meta property="og:title" content="%s">' % title,
            '<meta property="og:description" content="%s">' % desc,
            '<meta property="og:image" content="https://www.brokenwithdrg.com/og-image_1200x630.png">',
            '<meta name="twitter:card" content="summary_large_image">',
            '<meta name="twitter:image" content="https://www.brokenwithdrg.com/og-image_1200x630.png">',
        ]
    meta.append('<style>html,body{margin:0}:root{padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}img{max-width:100%}[hidden]{display:none!important}</style>')
    return '\n' + '\n'.join(meta) + '\n'

def build(template, out, extra, source=None):
    h = source if source is not None else open(os.path.join(SRC, template)).read()
    h = h.replace('<!--LOCKUP-->', path('UNBROKEN_Primary_Lockup_Bone.svg')).replace('<!--ICON-->', path('UNBROKEN_Icon_Bone.svg'))
    title_end = h.index('</title>') + len('</title>')
    body_start = h.index('<svg width="0"')
    doc = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n' + h[:title_end] + extra +
           h[title_end:body_start].replace('<meta name="claude:viewport-fit-sides" content="cover">\n', '') +
           '</head>\n<body>\n' + h[body_start:] + '\n</body>\n</html>\n')
    doc = '\n'.join(l.strip() for l in doc.split('\n') if l.strip()) + '\n'
    if out:
        open(os.path.join(OUT, out), 'w').write(doc)
        print('built public/%s' % out, len(doc))
    return doc


def rewrap(name, page, var):
    """No password: keep the encrypted content as it is, rebuild only the password screen around it
    (so changes to the screen in sealed.py still ship)."""
    from sealed import gate_page, blob_from
    path = os.path.join(OUT, name)
    blob = blob_from(open(path).read()) if os.path.exists(path) else None
    if not blob:
        print('skipped public/%s (set %s to build it)' % (name, var))
        return
    open(path, 'w').write(gate_page(blob, page))
    print('rebuilt the password screen of public/%s (content unchanged; set %s to rebuild the content)' % (name, var))


def build_partners():
    """The partner deck is private and the repo is public: see src/sealed.py."""
    from sealed import seal, unseal, gate_page
    # The gate trims and lowercases what people type, so the key is derived the same way.
    password = (os.environ.get('PARTNER_PASSWORD') or '').strip().lower()
    plain, sealed_src = os.path.join(SRC, 'partners.html'), os.path.join(SRC, 'partners.html.enc')
    if not password:
        rewrap('partners.html', 'partners', 'PARTNER_PASSWORD')
        return
    if os.path.exists(plain):
        source = open(plain).read()
        open(sealed_src, 'w').write(json.dumps(seal(source, password)) + '\n')
        print('sealed src/partners.html.enc')
    else:
        source = unseal(json.load(open(sealed_src)), password)
    doc = build('partners.html', None, head_extra('https://www.brokenwithdrg.com/partners', '', '', private=True), source)
    open(os.path.join(OUT, 'partners.html'), 'w').write(gate_page(seal(doc, password)))
    print('built public/partners.html (encrypted)')

def _zip(root, prefix=''):
    """A stored (uncompressed) zip of root, plus where each file's bytes sit inside it."""
    import io, zipfile
    buf, names = io.BytesIO(), []
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_STORED) as z:
        for d, _, fs in sorted(os.walk(root)):
            for f in sorted(fs):
                if f.startswith('.'):
                    continue
                full = os.path.join(d, f)
                rel = os.path.relpath(full, root).replace(os.sep, '/')
                z.write(full, prefix + rel)
                names.append(rel)
    data = buf.getvalue()
    offsets = {}
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for rel in names:
            info = z.getinfo(prefix + rel)
            # local header: 30 bytes + name + extra field, then the stored file bytes
            n, e = int.from_bytes(data[info.header_offset + 26:info.header_offset + 28], 'little'), int.from_bytes(data[info.header_offset + 28:info.header_offset + 30], 'little')
            start = info.header_offset + 30 + n + e
            assert data[start:start + info.file_size] == open(os.path.join(root, rel), 'rb').read()
            offsets[rel] = [start, info.file_size]
    return data, offsets


def build_brandkit():
    """The private brand kit (/brand-kit): an encrypted page plus an encrypted bundle of the files
    in src/brand/kit/ (see src/make_kit.py). Same scheme and source handling as the partner page."""
    from sealed import seal, unseal, seal_bytes, gate_page
    password = (os.environ.get('BRANDKIT_PASSWORD') or '').strip().lower()
    plain, sealed_src = os.path.join(SRC, 'brandkit.html'), os.path.join(SRC, 'brandkit.html.enc')
    if not password:
        rewrap('brand-kit.html', 'brandkit', 'BRANDKIT_PASSWORD')
        return
    if os.path.exists(plain):
        source = open(plain).read()
        open(sealed_src, 'w').write(json.dumps(seal(source, password)) + '\n')
        print('sealed src/brandkit.html.enc')
    else:
        source = unseal(json.load(open(sealed_src)), password)

    kit_dir = os.path.join(SRC, 'brand', 'kit')
    kit, offsets = _zip(kit_dir, 'UNBROKEN_Brand_Kit/')
    fonts, _ = _zip(os.path.join(kit_dir, '02_Fonts'), 'UNBROKEN_Fonts/')
    files = {k: v for k, v in offsets.items()}
    files['UNBROKEN_Fonts.zip'] = [len(kit), len(fonts)]
    header, ct = seal_bytes(kit + fonts, password)
    open(os.path.join(OUT, 'brand-kit.bin'), 'wb').write(ct)
    meta = dict(header, url='/brand-kit.bin', name='UNBROKEN_Brand_Kit.zip', zip=[0, len(kit)], files=files)
    size = '%.1f MB' % (len(kit) / 1e6)
    source = source.replace('/*KIT*/null', json.dumps(meta, separators=(',', ':'))).replace('{{KIT_SIZE}}', size)
    doc = build('brandkit.html', None, head_extra('https://www.unbrokenwithdrg.com/brand-kit', '', '', private=True), source)
    open(os.path.join(OUT, 'brand-kit.html'), 'w').write(gate_page(seal(doc, password), 'brandkit'))
    print('built public/brand-kit.html + brand-kit.bin (encrypted, %s kit)' % size)

os.makedirs(OUT, exist_ok=True)
build('template.html', 'index.html', head_extra('https://www.brokenwithdrg.com/', 'UNBROKEN with Dr. G',
      'Everybody breaks. Different sports. Same scars. A YouTube series, coming soon.'))
build_partners()
build_brandkit()
for f in ['favicon.ico', 'favicon-32x32.png', 'apple-touch-icon.png', 'og-image_1200x630.png']:
    shutil.copy(os.path.join(SRC, 'brand', f), OUT)
