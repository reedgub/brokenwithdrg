"""Renders the downloadable brand-kit files from the master logo SVGs in src/brand/.

Run from the repo root when the master logos change: python3 src/make_kit.py
Needs rsvg-convert (librsvg) and Pillow. Writes src/brand/kit/, which src/build.py
zips into the private /brand-kit page. Fonts in src/brand/kit/02_Fonts are checked in
(Archivo, SIL Open Font License) and are not touched here.
"""
import os, re, shutil, subprocess
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAND = os.path.join(ROOT, 'src', 'brand')
KIT = os.path.join(BRAND, 'kit')
INK, BONE = '#0B0B0B', '#F1ECE3'


def recolor(svg, color):
    return re.sub(r'fill="[^"]*"', 'fill="%s"' % color, svg)


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'w').write(data)


def render(svg_path, out, width=None, height=None, fmt='png'):
    cmd = ['rsvg-convert', '-f', fmt, '-o', out]
    if width: cmd += ['-w', str(width)]
    if height: cmd += ['-h', str(height)]
    subprocess.run(cmd + [svg_path], check=True)


def slate(logo_png, out, size, bg, frac):
    """Logo centred on a solid frame, logo width = frac of frame width."""
    W, H = size
    canvas = Image.new('RGB', size, bg)
    logo = Image.open(logo_png).convert('RGBA')
    w = int(W * frac); h = round(logo.height * w / logo.width)
    logo = logo.resize((w, h), Image.LANCZOS)
    canvas.paste(logo, ((W - w) // 2, (H - h) // 2), logo)
    canvas.save(out, optimize=True)


def main():
    logo_dir = os.path.join(KIT, '01_Logo')
    social_dir = os.path.join(KIT, '03_Social')
    for d in (logo_dir, social_dir):
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)

    masters = {
        'Lockup': open(os.path.join(BRAND, 'UNBROKEN_Primary_Lockup_Bone.svg')).read(),
        'Icon': open(os.path.join(BRAND, 'UNBROKEN_Icon_Bone.svg')).read(),
    }
    for name, svg in masters.items():
        for tone, color in (('Bone', BONE), ('Ink', INK)):
            base = os.path.join(logo_dir, 'UNBROKEN_%s_%s' % (name, tone))
            write(base + '.svg', recolor(svg, color))
            render(base + '.svg', base + '.pdf', fmt='pdf')
            if name == 'Lockup':
                render(base + '.svg', base + '_4000px.png', width=4000)
            else:
                render(base + '.svg', base + '_2048px.png', width=2048)

    # Editor slates and avatars (solid backgrounds)
    lb, li = [os.path.join(logo_dir, 'UNBROKEN_Lockup_%s_4000px.png' % t) for t in ('Bone', 'Ink')]
    ib, ii = [os.path.join(logo_dir, 'UNBROKEN_Icon_%s_2048px.png' % t) for t in ('Bone', 'Ink')]
    slate(lb, os.path.join(logo_dir, 'UNBROKEN_Slate_Bone-on-Ink_3840x2160.png'), (3840, 2160), INK, .62)
    slate(li, os.path.join(logo_dir, 'UNBROKEN_Slate_Ink-on-Bone_3840x2160.png'), (3840, 2160), BONE, .62)
    slate(ib, os.path.join(social_dir, 'UNBROKEN_Avatar_Bone-on-Ink_2048.png'), (2048, 2048), INK, .66)
    slate(ib, os.path.join(social_dir, 'UNBROKEN_YouTube-Avatar_800.png'), (800, 800), INK, .66)
    slate(ii, os.path.join(social_dir, 'UNBROKEN_Avatar_Ink-on-Bone_2048.png'), (2048, 2048), BONE, .66)
    shutil.copy(os.path.join(BRAND, 'og-image_1200x630.png'), os.path.join(social_dir, 'UNBROKEN_Share-Card_1200x630.png'))
    print('wrote', KIT)


if __name__ == '__main__':
    main()
