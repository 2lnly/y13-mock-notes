"""Extract every slide of a .pptx into structured HTML (titles, bullets, tables, images, equations, notes)."""
import re, posixpath, colorsys
from html import escape
from lxml import etree
from pptx import Presentation
from pptx.opc.constants import RELATIONSHIP_TYPE as RT
import omml, media

NS = {
    'p': 'http://schemas.openxmlformats.org/presentationml/2006/main',
    'a': 'http://schemas.openxmlformats.org/drawingml/2006/main',
    'r': 'http://schemas.openxmlformats.org/officeDocument/2006/relationships',
    'mc': 'http://schemas.openxmlformats.org/markup-compatibility/2006',
    'a14': 'http://schemas.microsoft.com/office/drawing/2010/main',
    'm': 'http://schemas.openxmlformats.org/officeDocument/2006/math',
    'p14': 'http://schemas.microsoft.com/office/powerpoint/2010/main',
    'c': 'http://schemas.openxmlformats.org/drawingml/2006/chart',
    'dgm': 'http://schemas.openxmlformats.org/drawingml/2006/diagram',
    'asvg': 'http://schemas.microsoft.com/office/drawing/2016/SVG/main',
}
RID = '{%s}id' % NS['r']
REMBED = '{%s}embed' % NS['r']
RLINK = '{%s}link' % NS['r']


def T(tag):
    pfx, name = tag.split(':')
    return '{%s}%s' % (NS[pfx], name)


def local(el):
    t = el.tag
    return t.split('}', 1)[1] if isinstance(t, str) and '}' in t else t


MONO = {'courier new', 'courier', 'consolas', 'menlo', 'monaco', 'lucida console', 'source code pro', 'roboto mono',
        'fira code', 'fira mono', 'inconsolata', 'dejavu sans mono', 'andale mono', 'ubuntu mono', 'jetbrains mono',
        'space mono', 'cascadia code', 'cascadia mono', 'sf mono', 'liberation mono', 'pt mono', 'ibm plex mono',
        'noto sans mono', 'courier prime', 'lucida sans typewriter', 'ocr a extended', 'source code variable'}

WINGDINGS = {'§': '▪', 'Ø': '➢', 'ü': '✓', 'q': '❑', 'v': '❖', 'n': '■', 'l': '●', 'Ü': '➔', 'à': '→', 'è': '➔',
             'ð': '⇨', 'Ÿ': '•', 'ª': '◆', 'o': '□', 'w': '◆', 'u': '◆', 't': '◆', 'p': '□', 'ä': '➤', 'Þ': '➔',
             'ê': '➤', 'û': '✗', 'ý': '☒', 'þ': '☑', 'J': '☺', 'L': '☹'}
SUPPORTED_REQ = {'a14', 'p14', 'a16', 'p15', 'p16', 'a15', 'p159', 'p1710', 'a1611', 'ahyp', 'p202'}


def choose_alt(ac):
    """pick a branch of mc:AlternateContent"""
    choice = ac.find(T('mc:Choice'))
    fb = ac.find(T('mc:Fallback'))
    if choice is not None:
        req = set((choice.get('Requires') or '').split())
        if req <= SUPPORTED_REQ or fb is None:
            return choice
    return fb if fb is not None else ac


# ---------------- numbering ----------------
def roman(n):
    vals = [(1000, 'm'), (900, 'cm'), (500, 'd'), (400, 'cd'), (100, 'c'), (90, 'xc'), (50, 'l'), (40, 'xl'),
            (10, 'x'), (9, 'ix'), (5, 'v'), (4, 'iv'), (1, 'i')]
    s = ''
    for v, r in vals:
        while n >= v:
            s += r
            n -= v
    return s


def alpha(n):
    s = ''
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(97 + r) + s
    return s


def autonum_label(typ, n):
    m = re.match(r'(arabic|alphaLc|alphaUc|romanLc|romanUc|circleNum\w*|ea\w*|hebrew\w*|arabicDb\w*|thai\w*|hindi\w*)(.*)', typ or 'arabicPeriod')
    base, suf = (m.group(1), m.group(2)) if m else ('arabic', 'Period')
    if base == 'alphaLc':
        v = alpha(n)
    elif base == 'alphaUc':
        v = alpha(n).upper()
    elif base == 'romanLc':
        v = roman(n)
    elif base == 'romanUc':
        v = roman(n).upper()
    else:
        v = str(n)
    if 'ParenBoth' in suf:
        return f'({v})'
    if 'ParenR' in suf:
        return f'{v})'
    if 'Period' in suf:
        return f'{v}.'
    if 'Minus' in suf:
        return f'- {v} -'
    return v


class Deck:
    def __init__(self, path, deck_id):
        self.path = path
        self.prs = Presentation(path)
        self.sw = self.prs.slide_width or 12192000
        self.sh = self.prs.slide_height or 6858000
        self.deck_id = deck_id
        self.slide_num = {s.part.partname: i for i, s in enumerate(self.prs.slides, 1)}
        self._theme_cache = {}
        self.issues = []
        self._count_images()

    # ---------- decorative image detection (logos repeated on many slides) ----------
    def _count_images(self):
        cnt = {}
        for s in self.prs.slides:
            seen = set()
            for blip in s._element.iter(T('a:blip')):
                rid = blip.get(REMBED)
                if not rid or rid not in s.part.rels:
                    continue
                rel = s.part.rels[rid]
                if rel.is_external:
                    continue
                seen.add(str(rel.target_part.partname))
            for pn in seen:
                cnt[pn] = cnt.get(pn, 0) + 1
        n = len(self.prs.slides)
        self.repeated = {pn for pn, c in cnt.items() if c >= 8 and c >= 0.25 * n}

    # ---------- theme colours ----------
    def theme(self, slide):
        master = slide.slide_layout.slide_master
        key = master.part.partname
        if key in self._theme_cache:
            return self._theme_cache[key]
        colors = {}
        try:
            tp = master.part.part_related_by(RT.THEME)
            th = etree.fromstring(tp.blob)
            cs = th.find('.//' + T('a:clrScheme'))
            for c in cs:
                srgb = c.find(T('a:srgbClr'))
                sys = c.find(T('a:sysClr'))
                if srgb is not None:
                    colors[local(c)] = srgb.get('val')
                elif sys is not None:
                    colors[local(c)] = sys.get('lastClr', '000000')
        except Exception:
            pass
        cmap = master._element.find(T('p:clrMap'))
        if cmap is not None:
            for k in ('bg1', 'tx1', 'bg2', 'tx2'):
                v = cmap.get(k)
                if v and v in colors:
                    colors[k] = colors[v]
        self._theme_cache[key] = colors
        return colors

    def color_hex(self, fill_parent, theme):
        """resolve a:solidFill under fill_parent to hex (no '#')."""
        sf = fill_parent.find(T('a:solidFill')) if fill_parent is not None else None
        if sf is None or len(sf) == 0:
            return None
        c = sf[0]
        t = local(c)
        if t == 'srgbClr':
            base = c.get('val')
        elif t == 'schemeClr':
            base = theme.get(c.get('val'))
        elif t == 'sysClr':
            base = c.get('lastClr')
        elif t == 'prstClr':
            base = PRST.get(c.get('val'))
        elif t == 'scrgbClr':
            try:
                base = '%02x%02x%02x' % tuple(int(int(c.get(k)) / 100000 * 255) for k in ('r', 'g', 'b'))
            except Exception:
                base = None
        else:
            base = None
        if not base:
            return None
        try:
            r, g, b = (int(base[i:i + 2], 16) / 255 for i in (0, 2, 4))
        except ValueError:
            return None
        h, l, s = colorsys.rgb_to_hls(r, g, b)
        for mod in c:
            mt = local(mod)
            v = int(mod.get('val', '100000')) / 100000
            if mt == 'lumMod':
                l *= v
            elif mt == 'lumOff':
                l += v
            elif mt == 'tint':
                l = l + (1 - l) * (1 - v)
            elif mt == 'shade':
                l = l * v
        l = max(0, min(1, l))
        r, g, b = colorsys.hls_to_rgb(h, l, s)
        return '%02x%02x%02x' % (round(r * 255), round(g * 255), round(b * 255))

    # ---------- placeholder inheritance ----------
    def ph_info(self, sp):
        ph = sp.find('.//' + T('p:nvPr') + '/' + T('p:ph'))
        if ph is None:
            return None
        return {'type': ph.get('type', 'obj' if ph.get('idx') else 'body'), 'idx': ph.get('idx')}

    def _find_ph(self, tree, info, by_idx=True):
        for sp in tree.iter(T('p:sp'), T('p:pic'), T('p:graphicFrame')):
            ph = sp.find('.//' + T('p:nvPr') + '/' + T('p:ph'))
            if ph is None:
                continue
            if by_idx and info['idx'] is not None and ph.get('idx') == info['idx']:
                return sp
        want = info['type']
        alias = {'obj': 'body', 'ctrTitle': 'title', 'subTitle': 'body'}
        for sp in tree.iter(T('p:sp')):
            ph = sp.find('.//' + T('p:nvPr') + '/' + T('p:ph'))
            if ph is None:
                continue
            t = ph.get('type', 'obj' if ph.get('idx') else 'body')
            if t == want or alias.get(t, t) == alias.get(want, want):
                return sp
        return None

    def inherited(self, slide, info):
        """returns [layout_sp, master_sp] for a placeholder (may contain None)."""
        if info is None:
            return []
        layout = slide.slide_layout._element
        master = slide.slide_layout.slide_master._element
        lsp = self._find_ph(layout, info)
        msp = self._find_ph(master, info, by_idx=False)
        return [lsp, msp]

    def xfrm(self, el, slide=None, info=None):
        t = local(el)
        if t == 'grpSp':
            x = el.find(T('p:grpSpPr') + '/' + T('a:xfrm'))
        elif t == 'graphicFrame':
            x = el.find(T('p:xfrm'))
        else:
            x = el.find(T('p:spPr') + '/' + T('a:xfrm'))
        if x is None and slide is not None and info is not None:
            for base in self.inherited(slide, info):
                if base is not None:
                    x = base.find(T('p:spPr') + '/' + T('a:xfrm'))
                    if x is not None:
                        break
        if x is None:
            return None
        off = x.find(T('a:off'))
        ext = x.find(T('a:ext'))
        try:
            return (int(off.get('y')), int(off.get('x')), int(ext.get('cx')), int(ext.get('cy')))
        except Exception:
            return None


PRST = {'red': 'FF0000', 'blue': '0000FF', 'green': '008000', 'yellow': 'FFFF00', 'orange': 'FFA500',
        'purple': '800080', 'black': '000000', 'white': 'FFFFFF', 'darkRed': '8B0000', 'darkBlue': '00008B',
        'darkGreen': '006400', 'magenta': 'FF00FF', 'cyan': '00FFFF', 'gray': '808080'}


class SlideCtx:
    def __init__(self, deck, slide, num):
        self.deck = deck
        self.slide = slide
        self.num = num
        self.part = slide.part
        self.theme = deck.theme(slide)
        self.text = []        # plain text pieces for search
        self.has_content = False
        self.title = None
        self.fragments = 0

    def rel(self, rid):
        if not rid or rid not in self.part.rels:
            return None
        return self.part.rels[rid]


# ---------------- runs / paragraphs ----------------
def run_html(r, ctx, is_field=False):
    tnode = r.find(T('a:t'))
    text = tnode.text if tnode is not None and tnode.text else ''
    if not text:
        return '', ''
    rpr = r.find(T('a:rPr'))
    h = escape(text)
    plain = text
    if rpr is not None:
        latin = rpr.find(T('a:latin'))
        if latin is not None and (latin.get('typeface') or '').lower() in MONO:
            h = f'<code>{h}</code>'
        try:
            bl = int(rpr.get('baseline', '0'))
        except ValueError:
            bl = 0
        if bl > 0:
            h = f'<sup>{h}</sup>'
        elif bl < 0:
            h = f'<sub>{h}</sub>'
        if rpr.get('b') == '1':
            h = f'<b>{h}</b>'
        if rpr.get('i') == '1':
            h = f'<i>{h}</i>'
        if rpr.get('u') and rpr.get('u') != 'none':
            h = f'<u>{h}</u>'
        if rpr.get('strike') and rpr.get('strike') != 'noStrike':
            h = f'<s>{h}</s>'
        if rpr.get('cap') == 'all':
            h = f'<span class="caps">{h}</span>'
        col = media.readable(ctx.deck.color_hex(rpr, ctx.theme))
        if col:
            h = f'<span class="c" style="--c:{col}">{h}</span>'
        hl = rpr.find(T('a:highlight'))
        if hl is not None and len(hl):
            c = hl[0].get('val') or PRST.get(hl[0].get('val', ''), None)
            if c:
                h = f'<mark style="--hl:#{c}">{h}</mark>'
        link = rpr.find(T('a:hlinkClick'))
        if link is not None:
            href = None
            action = link.get('action') or ''
            rel = ctx.rel(link.get(RID))
            if rel is not None:
                if rel.is_external:
                    href = rel.target_ref
                elif 'hlinksldjump' in action or rel.reltype.endswith('/slide'):
                    try:
                        n = ctx.deck.slide_num.get(rel.target_part.partname)
                        if n:
                            href = f'#s{n}'
                    except Exception:
                        pass
            if href:
                h = f'<a href="{escape(href)}" target="{"_self" if href.startswith("#") else "_blank"}">{h}</a>'
    return h, plain


def para_children(p, ctx):
    out, plain = [], []
    for ch in p:
        t = local(ch)
        if t in ('r', 'fld'):
            h, s = run_html(ch, ctx)
            out.append(h)
            plain.append(s)
        elif t == 'br':
            out.append('<br>')
            plain.append('\n')
        elif t == 'm':   # a14:m
            for mm in ch:
                if local(mm) in ('oMathPara', 'oMath'):
                    h, s = omml.math_to_mathml(mm, lambda rpr: media.readable(ctx.deck.color_hex(rpr, ctx.theme)))
                    out.append(h)
                    plain.append(s)
        elif t == 'AlternateContent':
            br = choose_alt(ch)
            fake = etree.Element('x')
            for c in br:
                fake.append(c.__copy__())
            h, s = para_children(fake, ctx)
            out.append(h)
            plain.append(s)
    return ''.join(out), ''.join(plain)


def bullet_props(chain):
    """first element in chain (list of pPr-like elements) that defines bullet info."""
    for el in chain:
        if el is None:
            continue
        for c in el:
            t = local(c)
            if t == 'buNone':
                return ('none', None, None)
            if t == 'buChar':
                font = None
                for c2 in el:
                    if local(c2) == 'buFont':
                        font = c2.get('typeface')
                return ('char', c.get('char', '•'), font)
            if t == 'buAutoNum':
                return ('auto', c.get('type', 'arabicPeriod'), int(c.get('startAt', '1')))
            if t == 'buBlip':
                return ('char', '•', None)
    return None


def lvl_ppr(sp, lvl):
    """the lvlNpPr of an sp's lstStyle"""
    if sp is None:
        return None
    ls = sp.find(T('p:txBody') + '/' + T('a:lstStyle'))
    if ls is None:
        return None
    return ls.find(T('a:lvl%dpPr' % (lvl + 1)))


def master_style(ctx, info, lvl):
    if info is None:
        return None
    ts = ctx.slide.slide_layout.slide_master._element.find(T('p:txStyles'))
    if ts is None:
        return None
    t = info['type']
    if t in ('title', 'ctrTitle'):
        st = ts.find(T('p:titleStyle'))
    elif t in ('body', 'obj', 'subTitle'):
        st = ts.find(T('p:bodyStyle'))
    else:
        st = ts.find(T('p:otherStyle'))
    if st is None:
        return None
    return st.find(T('a:lvl%dpPr' % (lvl + 1)))


def txbody_html(txbody, ctx, sp=None, info=None):
    """render paragraphs. returns (html, plain)."""
    if txbody is None:
        return '', ''
    bases = ctx.deck.inherited(ctx.slide, info) if info else []
    out, plain = [], []
    counters = {}
    prev_lvl = 0
    pending_empty = False
    for p in txbody.findall(T('a:p')):
        ppr = p.find(T('a:pPr'))
        lvl = int(ppr.get('lvl', '0')) if ppr is not None else 0
        inner, txt = para_children(p, ctx)
        if not txt.strip() and '<math' not in inner:
            pending_empty = bool(out)
            continue
        if pending_empty:
            out.append('<div class="gap"></div>')
            pending_empty = False
        chain = [ppr, lvl_ppr(sp, lvl)] + [lvl_ppr(b, lvl) for b in bases] + [master_style(ctx, info, lvl)]
        bp = bullet_props(chain)
        if info is None and bp is None:
            bp = ('none', None, None)
        if info is not None and info['type'] in ('title', 'ctrTitle', 'subTitle') and (bp is None):
            bp = ('none', None, None)
        if bp is None:
            bp = ('char', '•', None) if info is not None and info['type'] in ('body', 'obj') else ('none', None, None)
        for k in list(counters):
            if k > lvl:
                del counters[k]
        label = ''
        if bp[0] == 'char':
            ch = bp[1] or '•'
            if bp[2] and 'wingding' in bp[2].lower():
                ch = WINGDINGS.get(ch, '•')
            elif bp[2] and bp[2].lower() == 'symbol':
                ch = {'·': '•', '\uf0b7': '•', '§': '▪'}.get(ch, '•')
            elif ord(ch[0]) >= 0xF000:
                ch = '•'
            label = ch
            counters.pop(lvl, None)
        elif bp[0] == 'auto':
            n = counters.get(lvl, bp[2] - 1) + 1
            counters[lvl] = n
            label = autonum_label(bp[1], n)
        else:
            counters.pop(lvl, None)
        prev_lvl = lvl
        cls = f'p l{min(lvl, 6)}'
        algn = ppr.get('algn') if ppr is not None else None
        if algn == 'ctr':
            cls += ' ctr'
        elif algn == 'r':
            cls += ' rt'
        if label:
            cls += ' bu'
            out.append(f'<div class="{cls}"><span class="b">{escape(label)}</span><span class="t">{inner}</span></div>')
        else:
            out.append(f'<div class="{cls}">{inner}</div>')
        plain.append(txt)
    return ''.join(out), '\n'.join(plain)


# ---------------- tables ----------------
def table_html(tbl, ctx):
    tblpr = tbl.find(T('a:tblPr'))
    first_row = tblpr is not None and tblpr.get('firstRow') == '1'
    rows = []
    plain = []
    for ri, tr in enumerate(tbl.findall(T('a:tr'))):
        cells = []
        for tc in tr.findall(T('a:tc')):
            if tc.get('hMerge') == '1' or tc.get('vMerge') == '1':
                continue
            attrs = ''
            if tc.get('gridSpan'):
                attrs += f' colspan="{tc.get("gridSpan")}"'
            if tc.get('rowSpan'):
                attrs += f' rowspan="{tc.get("rowSpan")}"'
            tcpr = tc.find(T('a:tcPr'))
            bg = media.bg_color(ctx.deck.color_hex(tcpr, ctx.theme)) if tcpr is not None else None
            if bg:
                attrs += f' class="cf" style="--bg:{bg}"'
            h, s = txbody_html(tc.find(T('a:txBody')), ctx)
            tag = 'th' if (first_row and ri == 0) else 'td'
            cells.append(f'<{tag}{attrs}>{h}</{tag}>')
            plain.append(s)
        rows.append('<tr>' + ''.join(cells) + '</tr>')
    return '<div class="tbl"><table>' + ''.join(rows) + '</table></div>', ' | '.join(plain)


# ---------------- pictures / media ----------------
def width_style(ctx, xf, minpct=12):
    if not xf:
        return ''
    pct = max(minpct, min(100, xf[2] / ctx.deck.sw * 100 * 1.35))
    return f' style="width:{pct:.0f}%"'


def blip_image(blip, ctx, crop=None):
    """save image for an a:blip; returns media filename or None."""
    rid = blip.get(REMBED)
    # prefer SVG version if present
    svg = blip.find('.//' + T('asvg:svgBlip'))
    if svg is not None:
        rel = ctx.rel(svg.get(REMBED))
        if rel is not None and not rel.is_external:
            name = media.save_image(rel.target_part.blob, 'svg')
            if name:
                return name, rel.target_part.partname
    rel = ctx.rel(rid)
    if rel is None:
        lrel = ctx.rel(blip.get(RLINK))
        if lrel is not None and lrel.is_external:
            return ('EXT:' + lrel.target_ref), None
        return None, None
    if rel.is_external:
        return ('EXT:' + rel.target_ref), None
    part = rel.target_part
    ext = posixpath.splitext(str(part.partname))[1]
    return media.save_image(part.blob, ext, crop), part.partname


def get_crop(pic):
    sr = pic.find('.//' + T('a:srcRect'))
    if sr is None:
        return None
    vals = tuple(int(sr.get(k, '0')) / 100000 for k in ('l', 't', 'r', 'b'))
    return vals if any(vals) else None


def pic_html(pic, ctx, xf):
    out = []
    nvpr = pic.find('.//' + T('p:nvPr'))
    # video / audio
    if nvpr is not None:
        for tag, kind in (('a:videoFile', 'video'), ('a:audioFile', 'audio'), ('a:wavAudioFile', 'audio')):
            v = nvpr.find(T(tag))
            if v is None:
                continue
            emb = None
            for m in nvpr.iter(T('p14:media')):
                emb = ctx.rel(m.get(REMBED))
            lrel = ctx.rel(v.get(RLINK)) or ctx.rel(v.get(REMBED))
            target = emb if (emb is not None and not emb.is_external) else lrel
            if target is not None and not target.is_external:
                part = target.target_part
                ext = posixpath.splitext(str(part.partname))[1].lstrip('.') or 'mp4'
                name = media.save_media(part.blob, ext)
                ctx.has_content = True
                if kind == 'video':
                    out.append(f'<video controls preload="none" src="@MEDIA@{name}"></video>')
                else:
                    out.append(f'<audio controls preload="none" src="@MEDIA@{name}"></audio>')
            elif target is not None:
                url = target.target_ref
                ctx.has_content = True
                ctx.text.append(url)
                out.append(f'<div class="link">▶ Linked {kind}: <a href="{escape(url)}" target="_blank">{escape(url)}</a></div>')
            break
    blip = pic.find('.//' + T('a:blip'))
    if blip is None:
        return ''.join(out)
    name, partname = blip_image(blip, ctx, get_crop(pic))
    if partname is not None and str(partname) in ctx.deck.repeated and xf and xf[2] < 0.2 * ctx.deck.sw:
        return ''.join(out)   # small logo repeated across the deck (still visible in slide image)
    if xf and xf[2] < 0.11 * ctx.deck.sw and xf[3] < 0.16 * ctx.deck.sh:
        ctx.fragments += 1
        return ''.join(out)   # tiny clip-art fragment of a composed diagram (visible in slide image)
    if name and name.startswith('EXT:'):
        url = name[4:]
        out.append(f'<div class="link">Linked image: <a href="{escape(url)}" target="_blank">{escape(url)}</a></div>')
    elif name:
        ctx.has_content = True
        descr = pic.find('.//' + T('p:cNvPr'))
        alt = escape((descr.get('descr') or '') if descr is not None else '')
        out.append(f'<figure{width_style(ctx, xf)}><img loading="lazy" src="@MEDIA@{name}" alt="{alt}"></figure>')
    return ''.join(out)


# ---------------- charts & smartart ----------------
def chart_html(gd, ctx):
    ch = gd.find(T('c:chart'))
    rel = ctx.rel(ch.get(RID)) if ch is not None else None
    if rel is None:
        return ''
    x = etree.fromstring(rel.target_part.blob)
    title = ' '.join(t.text or '' for t in x.iterfind('.//' + T('c:title') + '//' + T('a:t')))
    series = []
    cats = []
    for ser in x.iter(T('c:ser')):
        name = ' '.join(v.text or '' for v in ser.iterfind(T('c:tx') + '//' + T('c:v')))
        c = [v.text for v in ser.iterfind(T('c:cat') + '//' + T('c:pt') + '/' + T('c:v'))]
        vals = [v.text for v in ser.iterfind(T('c:val') + '//' + T('c:pt') + '/' + T('c:v'))]
        if not vals:
            vals = [v.text for v in ser.iterfind(T('c:yVal') + '//' + T('c:pt') + '/' + T('c:v'))]
            c = c or [v.text for v in ser.iterfind(T('c:xVal') + '//' + T('c:pt') + '/' + T('c:v'))]
        if c:
            cats = c
        series.append((name, vals))
    rows = ['<tr><th></th>' + ''.join(f'<th>{escape(n)}</th>' for n, _ in series) + '</tr>']
    for i in range(max([len(cats)] + [len(v) for _, v in series])):
        cat = cats[i] if i < len(cats) else ''
        rows.append(f'<tr><td>{escape(cat or "")}</td>' + ''.join(f'<td>{escape(v[i]) if i < len(v) and v[i] else ""}</td>' for _, v in series) + '</tr>')
    ctx.has_content = True
    ctx.text.append(title)
    cap = f'<div class="cap">Chart data{": " + escape(title) if title.strip() else ""}</div>'
    return f'<div class="chart">{cap}<div class="tbl"><table>{"".join(rows)}</table></div></div>'


def smartart_html(gd, ctx):
    ri = gd.find(T('dgm:relIds'))
    if ri is None:
        return ''
    rel = ctx.rel(ri.get('{%s}dm' % NS['r']))
    if rel is None:
        return ''
    x = etree.fromstring(rel.target_part.blob)
    items = []
    for pt in x.iter(T('dgm:pt')):
        if pt.get('type') not in (None, 'node'):
            continue
        tb = pt.find(T('dgm:t'))
        if tb is None:
            continue
        h, s = txbody_html(tb, ctx)
        if s.strip():
            items.append(h)
            ctx.text.append(s)
    if not items:
        return ''
    ctx.has_content = True
    return '<div class="smartart">' + ''.join(f'<div class="sa-item">{i}</div>' for i in items) + '</div>'


# ---------------- shapes ----------------
def collect(container, ctx):
    """flatten AlternateContent; return list of shape elements"""
    out = []
    for el in container:
        t = local(el)
        if t == 'AlternateContent':
            br = choose_alt(el)
            out.extend(collect(br, ctx))
        elif t in ('sp', 'pic', 'graphicFrame', 'grpSp', 'cxnSp', 'contentPart'):
            out.append(el)
    return out


def is_hidden(el):
    c = el.find('.//' + T('p:cNvPr'))
    return c is not None and c.get('hidden') in ('1', 'true')


def render_shapes(container, ctx, top=False):
    shapes = [s for s in collect(container, ctx) if not is_hidden(s)]
    items = []
    for i, el in enumerate(shapes):
        info = ctx.deck.ph_info(el) if local(el) in ('sp', 'pic', 'graphicFrame') else None
        xf = ctx.deck.xfrm(el, ctx.slide, info)
        is_title = info is not None and info['type'] in ('title', 'ctrTitle')
        y, x = (xf[0], xf[1]) if xf else (10 ** 9, 0)
        if is_title and top:
            y = -1
        items.append(((y, x, i), el, info, xf, is_title))
    # full-slide background pictures that sit behind text are left to the slide preview
    skip = set()
    if top:
        sw, sh = ctx.deck.sw, ctx.deck.sh
        for k, (_, el, info, xf, is_title) in enumerate(items):
            if local(el) != 'pic' or not xf or xf[2] < 0.95 * sw or xf[3] < 0.95 * sh:
                continue
            z = shapes.index(el)
            if any(local(o) == 'sp' and shapes.index(o) > z and ''.join(o.itertext()).strip() for o in shapes):
                skip.add(id(el))
    items.sort(key=lambda t: t[0])
    out = []
    for _, el, info, xf, is_title in items:
        t = local(el)
        if id(el) in skip:
            continue
        if t == 'sp':
            txb = el.find(T('p:txBody'))
            h, s = txbody_html(txb, ctx, el, info)
            # picture fill inside a shape
            bf = el.find(T('p:spPr') + '/' + T('a:blipFill'))
            if bf is not None:
                blip = bf.find(T('a:blip'))
                if blip is not None:
                    name, pn = blip_image(blip, ctx, get_crop(el))
                    if name and not name.startswith('EXT:') and not (pn is not None and str(pn) in ctx.deck.repeated):
                        ctx.has_content = True
                        out.append(f'<figure{width_style(ctx, xf)}><img loading="lazy" src="@MEDIA@{name}" alt=""></figure>')
            if not s.strip() and '<math' not in h:
                continue
            ctx.has_content = True
            ctx.text.append(s)
            if is_title and top and ctx.title is None:
                ctx.title = s.strip()
                out.append(f'<h2 class="st">{h}</h2>')
                continue
            cls = 'shape'
            if info is not None and info['type'] == 'subTitle':
                cls += ' sub'
            sppr = el.find(T('p:spPr'))
            fill = media.bg_color(ctx.deck.color_hex(sppr, ctx.theme)) if sppr is not None else None
            if fill and not is_title:
                cls += ' boxed'
                out.append(f'<div class="{cls}" style="--bg:{fill}">{h}</div>')
            else:
                out.append(f'<div class="{cls}">{h}</div>')
        elif t == 'pic':
            out.append(pic_html(el, ctx, xf))
        elif t == 'grpSp':
            inner = render_shapes(el, ctx)
            if inner.strip():
                out.append(f'<div class="grp">{inner}</div>')
        elif t == 'graphicFrame':
            gd = el.find('.//' + T('a:graphicData'))
            if gd is None:
                continue
            uri = gd.get('uri', '')
            if uri.endswith('/table'):
                tbl = gd.find(T('a:tbl'))
                if tbl is not None:
                    h, s = table_html(tbl, ctx)
                    ctx.has_content = True
                    ctx.text.append(s)
                    out.append(h)
            elif uri.endswith('/chart'):
                out.append(chart_html(gd, ctx))
            elif uri.endswith('/diagram'):
                out.append(smartart_html(gd, ctx))
            else:   # OLE objects etc: show their preview pictures
                for pic in gd.iter(T('p:pic')):
                    out.append(pic_html(pic, ctx, xf))
    return ''.join(out)


def notes_html(slide, ctx):
    if not slide.has_notes_slide:
        return '', ''
    ns = slide.notes_slide._element
    out, plain = [], []
    for sp in ns.iter(T('p:sp')):
        ph = sp.find('.//' + T('p:nvPr') + '/' + T('p:ph'))
        if ph is None or ph.get('type') != 'body':
            continue
        h, s = txbody_html(sp.find(T('p:txBody')), ctx)
        if s.strip() and not re.fullmatch(r'[\d\s]*', s):
            out.append(h)
            plain.append(s)
    return ''.join(out), '\n'.join(plain)


def convert(path, deck_id):
    """returns dict(slides=[{num,title,html,notes,text,empty}], issues=[])"""
    deck = Deck(path, deck_id)
    slides = []
    for num, slide in enumerate(deck.prs.slides, 1):
        ctx = SlideCtx(deck, slide, num)
        try:
            body = render_shapes(slide.shapes._spTree, ctx, top=True)
        except Exception as e:
            import traceback
            traceback.print_exc()
            deck.issues.append(f'slide {num}: {e}')
            body = ''
        try:
            nh, ns = notes_html(slide, ctx)
        except Exception as e:
            nh, ns = '', ''
        text = '\n'.join(t for t in ctx.text if t and t.strip())
        first_line = next((l.strip() for l in text.split('\n') if l.strip()), '')
        slides.append({
            'num': num,
            'title': ctx.title or '',
            'label': (ctx.title or first_line)[:90],
            'html': body,
            'notes': nh,
            'text': text + ('\n' + ns if ns else ''),
            'empty': not ctx.has_content,
            'composite': ctx.fragments > 0,
        })
    return {'slides': slides, 'issues': deck.issues, 'aspect': deck.sw / deck.sh}
