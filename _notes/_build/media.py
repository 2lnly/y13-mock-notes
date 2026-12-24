"""Save images/media extracted from documents into _notes/media (deduplicated by content hash)."""
import hashlib, io, os, subprocess, shutil, colorsys
from PIL import Image
from common import OUT, SCRATCH

MEDIA = os.path.join(OUT, 'media')
VEC = os.path.join(SCRATCH, 'vector')
os.makedirs(MEDIA, exist_ok=True)
os.makedirs(VEC, exist_ok=True)

MAX_DIM = 2400
_pending_vector = {}   # hash -> (srcpath, outname)
_cache = {}


def sniff(blob, ext):
    ext = (ext or '').lower().lstrip('.')
    if blob[:8] == b'\x89PNG\r\n\x1a\n':
        return 'png'
    if blob[:3] == b'\xff\xd8\xff':
        return 'jpeg'
    if blob[:4] == b'GIF8':
        return 'gif'
    if blob[:4] in (b'II*\x00', b'MM\x00*'):
        return 'tiff'
    if len(blob) > 44 and blob[40:44] == b' EMF':
        return 'emf'
    if blob[:4] in (b'\xd7\xcd\xc6\x9a', b'\x01\x00\x09\x00', b'\x02\x00\x09\x00'):
        return 'wmf'
    if blob[:4] == b'RIFF' and blob[8:12] == b'WEBP':
        return 'webp'
    if blob[:5] == b'<?xml' or blob[:4] == b'<svg' or b'<svg' in blob[:500]:
        return 'svg'
    if blob[:2] == b'BM':
        return 'bmp'
    if blob[:4] == b'II\xbc\x01':
        return 'wdp'
    return ext or 'bin'


def _crop(img, crop):
    if not crop:
        return img
    l, t, r, b = crop
    if not any((l, t, r, b)):
        return img
    w, h = img.size
    box = (int(w * max(l, 0)), int(h * max(t, 0)), int(w * (1 - max(r, 0))), int(h * (1 - max(b, 0))))
    if box[2] - box[0] < 4 or box[3] - box[1] < 4:
        return img
    return img.crop(box)


def save_image(blob, ext_hint='', crop=None):
    """returns filename (relative to MEDIA) or None if unsupported."""
    key = (hashlib.sha1(blob).hexdigest(), crop)
    if key in _cache:
        return _cache[key]
    kind = sniff(blob, ext_hint)
    h = hashlib.sha1(blob + repr(crop).encode()).hexdigest()[:20]
    name = None
    try:
        if kind in ('emf', 'wmf'):
            if os.path.exists(os.path.join(MEDIA, f'{h}.png')):
                _cache[key] = f'{h}.png'
                return f'{h}.png'
            src = os.path.join(VEC, f'{h}.{kind}')
            if not os.path.exists(src):
                with open(src, 'wb') as f:
                    f.write(blob)
            name = f'{h}.png'
            _pending_vector[h] = (src, name, crop)
        elif kind == 'svg':
            name = f'{h}.svg'
            _write(name, blob)
        elif kind == 'wdp':
            name = None
        elif kind == 'gif' and not crop:
            name = f'{h}.gif'
            _write(name, blob)
        elif kind in ('png', 'jpeg', 'gif', 'tiff', 'bmp', 'webp'):
            img = Image.open(io.BytesIO(blob))
            changed = False
            if kind in ('tiff', 'bmp') or crop:
                changed = True
            if max(img.size) > MAX_DIM:
                changed = True
            if not changed:
                name = f'{h}.{"jpg" if kind == "jpeg" else kind}'
                _write(name, blob)
            else:
                img.load()
                img = _crop(img, crop)
                if max(img.size) > MAX_DIM:
                    img.thumbnail((MAX_DIM, MAX_DIM), Image.LANCZOS)
                has_alpha = img.mode in ('RGBA', 'LA', 'P') and ('transparency' in img.info or img.mode != 'P')
                if kind == 'jpeg' or (kind == 'tiff' and not has_alpha and img.mode in ('RGB', 'CMYK', 'L')):
                    if img.mode not in ('RGB', 'L'):
                        img = img.convert('RGB')
                    name = f'{h}.jpg'
                    buf = io.BytesIO()
                    img.save(buf, 'JPEG', quality=88)
                else:
                    if img.mode not in ('RGB', 'RGBA', 'L', 'LA', 'P'):
                        img = img.convert('RGBA')
                    name = f'{h}.png'
                    buf = io.BytesIO()
                    img.save(buf, 'PNG', optimize=False)
                _write(name, buf.getvalue())
        else:
            name = None
    except Exception as e:  # unreadable image
        print('  ! image error', kind, e)
        name = None
    _cache[key] = name
    return name


def save_media(blob, ext):
    """audio/video: saved verbatim."""
    h = hashlib.sha1(blob).hexdigest()[:20]
    name = f'{h}.{ext.lower()}'
    _write(name, blob)
    return name


def _write(name, data):
    p = os.path.join(MEDIA, name)
    if not os.path.exists(p):
        with open(p, 'wb') as f:
            f.write(data)


def _trim(img):
    """cut away empty (white/transparent) margins around converted vector drawings."""
    from PIL import ImageChops
    rgba = img.convert('RGBA')
    alpha_box = rgba.getchannel('A').getbbox()
    bg = Image.new('RGB', rgba.size, (255, 255, 255))
    comp = Image.alpha_composite(Image.new('RGBA', rgba.size, (255, 255, 255, 255)), rgba).convert('RGB')
    diff = ImageChops.difference(comp, bg).convert('L').point(lambda v: 255 if v > 12 else 0)
    box = diff.getbbox()
    if not box:
        return img
    pad = 6
    box = (max(0, box[0] - pad), max(0, box[1] - pad), min(img.width, box[2] + pad), min(img.height, box[3] + pad))
    return img.crop(box)


def flush_vectors():
    """convert pending EMF/WMF files to PNG with LibreOffice (batch)."""
    todo = {h: v for h, v in _pending_vector.items() if not os.path.exists(os.path.join(MEDIA, v[1]))}
    if not todo:
        return
    outdir = os.path.join(VEC, 'png')
    os.makedirs(outdir, exist_ok=True)
    srcs = [v[0] for v in todo.values()]
    prof = os.path.join(SCRATCH, 'profiles', 'vec')
    for i in range(0, len(srcs), 40):
        subprocess.run(['soffice', f'-env:UserInstallation=file://{prof}', '--headless', '--norestore',
                        '--convert-to', 'png', '--outdir', outdir] + srcs[i:i + 40],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900)
    ok = 0
    for h, (src, name, crop) in todo.items():
        png = os.path.join(outdir, os.path.splitext(os.path.basename(src))[0] + '.png')
        if os.path.exists(png):
            img = Image.open(png)
            img.load()
            img = _crop(img, crop)
            img = _trim(img)
            img.save(os.path.join(MEDIA, name))
            ok += 1
    print(f'  vector images converted: {ok}/{len(todo)}')


def missing_vectors():
    return {v[1] for v in _pending_vector.values() if not os.path.exists(os.path.join(MEDIA, v[1]))}


# ---------- colors ----------
def _lum(r, g, b):
    def ch(c):
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def readable(hexcolor):
    """keep meaningful (saturated) text colours; drop black/white/grey; darken ones too light to read on white."""
    if not hexcolor or len(hexcolor) != 6:
        return None
    try:
        r, g, b = (int(hexcolor[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return None
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if s < 0.28 or l < 0.12 or l > 0.93:
        return None
    # ensure contrast >= 3.6 against white
    for _ in range(40):
        if 1.05 / (_lum(r, g, b) + 0.05) >= 3.6:
            break
        l -= 0.02
        r, g, b = colorsys.hls_to_rgb(h, l, s)
    return '#%02x%02x%02x' % (round(r * 255), round(g * 255), round(b * 255))


def bg_color(hexcolor):
    """background fill colour for cells/highlights (kept unless white-ish)."""
    if not hexcolor or len(hexcolor) != 6:
        return None
    try:
        r, g, b = (int(hexcolor[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except ValueError:
        return None
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    if l > 0.95:
        return None
    return '#' + hexcolor.lower()
