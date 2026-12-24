"""Convert .docx to HTML keeping colours, highlights, code fonts, tables, numbering, images and equations."""
import zipfile, posixpath, re
from html import escape
from lxml import etree
import omml, media
from pptx2html import MONO, roman, alpha

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
PR = 'http://schemas.openxmlformats.org/package/2006/relationships'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
V = 'urn:schemas-microsoft-com:vml'
M = omml.M
MC = 'http://schemas.openxmlformats.org/markup-compatibility/2006'


def w(t):
    return '{%s}%s' % (W, t)


def wv(el, default=None):
    if el is None:
        return default
    return el.get(w('val'), default)


def local(el):
    return omml.local(el)


HL = {'yellow': 'ffff00', 'green': '00ff00', 'cyan': '00ffff', 'magenta': 'ff00ff', 'blue': '0000ff', 'red': 'ff0000',
      'darkBlue': '000080', 'darkCyan': '008080', 'darkGreen': '008000', 'darkMagenta': '800080', 'darkRed': '800000',
      'darkYellow': '808000', 'darkGray': '808080', 'lightGray': 'c0c0c0', 'black': '000000', 'white': 'ffffff'}


class Doc:
    def __init__(self, path):
        self.z = zipfile.ZipFile(path)
        self.doc = etree.fromstring(self.z.read('word/document.xml'))
        self.rels = {}
        try:
            for r in etree.fromstring(self.z.read('word/_rels/document.xml.rels')):
                self.rels[r.get('Id')] = (r.get('Target'), r.get('TargetMode'))
        except KeyError:
            pass
        self.styles = {}
        try:
            st = etree.fromstring(self.z.read('word/styles.xml'))
            for s in st.findall(w('style')):
                sid = s.get(w('styleId'))
                name = wv(s.find(w('name')), sid) or ''
                based = wv(s.find(w('basedOn')))
                numpr = s.find(w('pPr') + '/' + w('numPr'))
                rpr = s.find(w('rPr'))
                self.styles[sid] = dict(name=name.lower(), based=based, numpr=numpr, rpr=rpr, type=s.get(w('type')))
        except KeyError:
            pass
        self.abstract = {}
        self.nums = {}
        try:
            nb = etree.fromstring(self.z.read('word/numbering.xml'))
            for an in nb.findall(w('abstractNum')):
                lvls = {}
                for lvl in an.findall(w('lvl')):
                    lvls[int(lvl.get(w('ilvl')))] = dict(fmt=wv(lvl.find(w('numFmt')), 'decimal'),
                                                         text=wv(lvl.find(w('lvlText')), ''),
                                                         start=int(wv(lvl.find(w('start')), '1')))
                self.abstract[an.get(w('abstractNumId'))] = lvls
            for n in nb.findall(w('num')):
                self.nums[n.get(w('numId'))] = wv(n.find(w('abstractNumId')))
        except KeyError:
            pass
        self.counters = {}
        self.text = []

    def style_chain(self, sid):
        seen = []
        while sid and sid in self.styles and sid not in seen:
            seen.append(sid)
            sid = self.styles[sid]['based']
        return [self.styles[s] for s in seen]

    def num_label(self, numid, ilvl):
        an = self.abstract.get(self.nums.get(numid))
        if not an:
            return '•'
        lv = an.get(ilvl) or an.get(0)
        if not lv:
            return '•'
        cnt = self.counters.setdefault(numid, {})
        for k in list(cnt):
            if k > ilvl:
                del cnt[k]
        cnt[ilvl] = cnt.get(ilvl, lv['start'] - 1) + 1
        if lv['fmt'] == 'bullet':
            t = lv['text'] or '•'
            if ord(t[0]) >= 0xF000 or t in ('\uf0b7', '·', ''):
                return '•'
            return {'o': '◦', '§': '▪', 'Ø': '➢', 'ü': '✓', 'q': '❑', 'v': '❖'}.get(t, t)
        if lv['fmt'] == 'none':
            return ''

        def fmt(level):
            l2 = an.get(level, lv)
            n = cnt.get(level, l2['start'])
            f = l2['fmt']
            if f == 'lowerLetter':
                return alpha(n)
            if f == 'upperLetter':
                return alpha(n).upper()
            if f == 'lowerRoman':
                return roman(n)
            if f == 'upperRoman':
                return roman(n).upper()
            return str(n)
        return re.sub(r'%(\d)', lambda m: fmt(int(m.group(1)) - 1), lv['text'])

    # ---------- images ----------
    def image(self, rid, cx=None, crop=None):
        if rid not in self.rels:
            return ''
        target, mode = self.rels[rid]
        if mode == 'External':
            return f'<div class="link">Linked image: <a href="{escape(target)}" target="_blank">{escape(target)}</a></div>'
        p = posixpath.normpath(posixpath.join('word', target)) if not target.startswith('/') else target.lstrip('/')
        try:
            blob = self.z.read(p)
        except KeyError:
            return ''
        name = media.save_image(blob, posixpath.splitext(p)[1], crop)
        if not name:
            return ''
        style = f' style="width:{cx / 9525:.0f}px"' if cx else ''
        return f'<img class="dimg" loading="lazy" src="@MEDIA@{name}"{style} alt="">'

    # ---------- runs ----------
    def run(self, r, state):
        rpr = r.find(w('rPr'))
        out = []
        plain = []
        for ch in r:
            t = local(ch)
            if t == 'fldChar':
                ft = ch.get(w('fldCharType'))
                if ft == 'begin':
                    state['fld'] = 'instr'
                elif ft == 'separate':
                    state['fld'] = 'result'
                elif ft == 'end':
                    state['fld'] = None
                continue
            if state.get('fld') == 'instr':
                continue
            if t == 't':
                out.append(escape(ch.text or ''))
                plain.append(ch.text or '')
            elif t == 'tab':
                out.append('\t')
                plain.append('\t')
            elif t in ('br', 'cr'):
                if ch.get(w('type')) == 'page':
                    out.append('</span><hr class="pb"><span>')
                else:
                    out.append('<br>')
                plain.append('\n')
            elif t == 'noBreakHyphen':
                out.append('-')
            elif t == 'sym':
                c = ch.get(w('char'), '')
                try:
                    cp = int(c, 16)
                    if cp >= 0xF000:
                        cp -= 0xF000
                    out.append(escape({0xFC: '✓', 0xFB: '✗', 0xE0: '→', 0xE8: '➔', 0xA7: '▪', 0xD8: '➢'}.get(cp, chr(cp))))
                except ValueError:
                    pass
            elif t == 'drawing':
                blip = ch.find('.//{%s}blip' % A)
                ext = ch.find('.//{%s}extent' % WP)
                sr = ch.find('.//{%s}srcRect' % A)
                crop = None
                if sr is not None:
                    crop = tuple(int(sr.get(k, '0')) / 100000 for k in ('l', 't', 'r', 'b'))
                    crop = crop if any(crop) else None
                if blip is not None:
                    img = self.image(blip.get('{%s}embed' % R), int(ext.get('cx')) if ext is not None else None, crop)
                    if ch.find('{%s}anchor' % WP) is not None:
                        state.setdefault('floats', []).append(img)   # floating picture: shown above its paragraph
                    else:
                        out.append(img)
                else:
                    # text boxes inside drawings
                    for tx in ch.iter(w('txbxContent')):
                        out.append('<div class="txbx">' + self.blocks(tx) + '</div>')
            elif t == 'pict':
                for im in ch.iter('{%s}imagedata' % V):
                    out.append(self.image(im.get('{%s}id' % R)))
                for tx in ch.iter(w('txbxContent')):
                    out.append('<div class="txbx">' + self.blocks(tx) + '</div>')
            elif t == 'AlternateContent':
                ch2 = ch.find('{%s}Choice' % MC)
                fb = ch.find('{%s}Fallback' % MC)
                use = fb if fb is not None else ch2
                fake = etree.Element(w('r'))
                if rpr is not None:
                    fake.append(rpr.__copy__())
                for c in use:
                    fake.append(c.__copy__())
                h, s = self.run(fake, state)
                out.append(h)
                plain.append(s)
        h = ''.join(out)
        s = ''.join(plain)
        if not h:
            return '', ''
        props = self.rprops(rpr, state.get('pstyle'))
        if props.get('mono'):
            h = f'<code>{h}</code>'
        if props.get('va') == 'superscript':
            h = f'<sup>{h}</sup>'
        elif props.get('va') == 'subscript':
            h = f'<sub>{h}</sub>'
        if props.get('b'):
            h = f'<b>{h}</b>'
        if props.get('i'):
            h = f'<i>{h}</i>'
        if props.get('u'):
            h = f'<u>{h}</u>'
        if props.get('strike'):
            h = f'<s>{h}</s>'
        if props.get('caps'):
            h = f'<span class="caps">{h}</span>'
        col = media.readable(props.get('color'))
        if col:
            h = f'<span class="c" style="--c:{col}">{h}</span>'
        if props.get('hl'):
            h = f'<mark style="--hl:#{props["hl"]}">{h}</mark>'
        return h, s

    def rprops(self, rpr, pstyle=None):
        props = {}
        chain = []
        if pstyle:
            chain += [s['rpr'] for s in reversed(self.style_chain(pstyle)) if s['rpr'] is not None]
        if rpr is not None:
            rs = wv(rpr.find(w('rStyle')))
            if rs:
                chain += [s['rpr'] for s in reversed(self.style_chain(rs)) if s['rpr'] is not None]
                if any(k in (self.styles.get(rs, {}).get('name') or '') for k in ('code', 'html')):
                    props['mono'] = True
            chain.append(rpr)
        for rp in chain:
            for tag, key in (('b', 'b'), ('i', 'i'), ('strike', 'strike'), ('dstrike', 'strike'), ('caps', 'caps')):
                el = rp.find(w(tag))
                if el is not None:
                    props[key] = wv(el, 'true') not in ('0', 'false', 'off')
            u = rp.find(w('u'))
            if u is not None:
                props['u'] = wv(u, 'single') != 'none'
            va = rp.find(w('vertAlign'))
            if va is not None:
                props['va'] = wv(va)
            c = rp.find(w('color'))
            if c is not None and wv(c) and wv(c) != 'auto':
                props['color'] = wv(c)
            hl = rp.find(w('highlight'))
            if hl is not None and wv(hl) not in (None, 'none'):
                props['hl'] = HL.get(wv(hl), 'ffff00')
            shd = rp.find(w('shd'))
            if shd is not None and shd.get(w('fill')) not in (None, 'auto', 'FFFFFF', 'ffffff'):
                props['hl'] = shd.get(w('fill'))
            f = rp.find(w('rFonts'))
            if f is not None:
                face = (f.get(w('ascii')) or f.get(w('hAnsi')) or '').lower()
                if face:
                    props['mono'] = face in MONO
        return props

    def inline(self, el, state):
        out, plain = [], []
        for ch in el:
            t = local(ch)
            ns = ch.tag.split('}')[0][1:] if isinstance(ch.tag, str) and '}' in ch.tag else ''
            if ns == M and t in ('oMath', 'oMathPara'):
                h, s = omml.math_to_mathml(ch)
                out.append(h)
                plain.append(s)
            elif t == 'r':
                h, s = self.run(ch, state)
                out.append(h)
                plain.append(s)
            elif t == 'hyperlink':
                h, s = self.inline(ch, state)
                rid = ch.get('{%s}id' % R)
                anchor = ch.get(w('anchor'))
                if rid and rid in self.rels:
                    h = f'<a href="{escape(self.rels[rid][0])}" target="_blank">{h}</a>'
                elif anchor:
                    h = f'<a href="#{escape(anchor)}">{h}</a>'
                out.append(h)
                plain.append(s)
            elif t in ('ins', 'smartTag', 'customXml', 'fldSimple', 'sdt', 'sdtContent', 'moveTo'):
                h, s = self.inline(ch, state)
                out.append(h)
                plain.append(s)
            elif t == 'bookmarkStart':
                nm = ch.get(w('name'))
                if nm and not nm.startswith('_'):
                    out.append(f'<a id="{escape(nm)}"></a>')
        return ''.join(out), ''.join(plain)

    def para(self, p):
        ppr = p.find(w('pPr'))
        pstyle = wv(ppr.find(w('pStyle'))) if ppr is not None else None
        state = {'pstyle': pstyle}
        inner, plain = self.inline(p, state)
        if plain.strip():
            self.text.append(plain)
        floats = ''.join(state.get('floats', []))
        if floats:
            floats = f'<div class="floats">{floats}</div>'
            if not plain.strip() and '<img' not in inner:
                return floats
        sname = (self.styles.get(pstyle, {}).get('name') or '') if pstyle else ''
        # numbering
        numpr = ppr.find(w('numPr')) if ppr is not None else None
        if numpr is None and pstyle:
            for s in self.style_chain(pstyle):
                if s['numpr'] is not None:
                    numpr = s['numpr']
                    break
        label = ''
        lvl = 0
        if numpr is not None:
            numid = wv(numpr.find(w('numId')))
            lvl = int(wv(numpr.find(w('ilvl')), '0'))
            if numid and numid != '0' and (plain.strip() or '<img' in inner):
                label = self.num_label(numid, lvl)
        if not plain.strip() and '<img' not in inner and '<math' not in inner and 'txbx' not in inner and 'pb' not in inner:
            return None
        cls = 'p'
        style = ''
        if ppr is not None:
            jc = wv(ppr.find(w('jc')))
            if jc == 'center':
                cls += ' ctr'
            elif jc in ('right', 'end'):
                cls += ' rt'
            ind = ppr.find(w('ind'))
            if ind is not None and not label:
                try:
                    left = int(ind.get(w('left')) or ind.get(w('start')) or 0)
                    if left > 200:
                        style = f' style="margin-left:{min(left / 1440, 4):.2f}in"'
                except ValueError:
                    pass
            shd = ppr.find(w('shd'))
            if shd is not None and shd.get(w('fill')) not in (None, 'auto', 'FFFFFF', 'ffffff'):
                cls += ' boxed'
                style = style[:-1] + f';--bg:#{shd.get(w("fill"))}"' if style else f' style="--bg:#{shd.get(w("fill"))}"'
        m = re.match(r'heading (\d)', sname)
        if m or sname == 'title':
            lv = int(m.group(1)) if m else 0
            tag = 'h%d' % min(6, lv + 2)
            return floats + f'<{tag} class="dh">{inner}</{tag}>'
        if sname == 'subtitle':
            cls += ' sub'
        if label:
            cls += f' bu l{min(lvl, 6)}'
            return floats + f'<div class="{cls}"{style}><span class="b">{escape(label)}</span><span class="t">{inner}</span></div>'
        return floats + f'<div class="{cls}"{style}>{inner}</div>'

    def table(self, tbl):
        rows = tbl.findall(w('tr'))
        grid = []   # per row: list of [col, span, cell_el, vmerge]
        for tr in rows:
            col = 0
            cells = []
            for tc in tr.findall(w('tc')):
                tcpr = tc.find(w('tcPr'))
                span = int(wv(tcpr.find(w('gridSpan')), '1')) if tcpr is not None else 1
                vm = tcpr.find(w('vMerge')) if tcpr is not None else None
                vmerge = None if vm is None else (wv(vm, 'continue'))
                cells.append([col, span, tc, vmerge, 1])
                col += span
            grid.append(cells)
        # rowspans
        for ri, cells in enumerate(grid):
            for c in cells:
                if c[3] == 'restart':
                    n = 1
                    for rj in range(ri + 1, len(grid)):
                        nxt = [d for d in grid[rj] if d[0] == c[0] and d[3] == 'continue']
                        if not nxt:
                            break
                        n += 1
                    c[4] = n
        out = []
        for cells in grid:
            tds = []
            for col, span, tc, vmerge, rowspan in cells:
                if vmerge == 'continue':
                    continue
                attrs = ''
                if span > 1:
                    attrs += f' colspan="{span}"'
                if rowspan > 1:
                    attrs += f' rowspan="{rowspan}"'
                tcpr = tc.find(w('tcPr'))
                shd = tcpr.find(w('shd')) if tcpr is not None else None
                if shd is not None:
                    bg = media.bg_color(shd.get(w('fill')) if shd.get(w('fill')) not in (None, 'auto') else None)
                    if bg:
                        attrs += f' class="cf" style="--bg:{bg}"'
                tds.append(f'<td{attrs}>{self.blocks(tc)}</td>')
            out.append('<tr>' + ''.join(tds) + '</tr>')
        return '<div class="tbl"><table>' + ''.join(out) + '</table></div>'

    def blocks(self, container):
        out = []
        gap = False
        for el in container:
            t = local(el)
            if t == 'p':
                h = self.para(el)
                if h is None:
                    gap = bool(out)
                    continue
                if gap:
                    out.append('<div class="gap"></div>')
                    gap = False
                out.append(h)
            elif t == 'tbl':
                out.append(self.table(el))
                gap = False
            elif t in ('sdt', 'sdtContent', 'customXml', 'ins'):
                out.append(self.blocks(el))
            elif t == 'AlternateContent':
                fb = el.find('{%s}Fallback' % MC)
                out.append(self.blocks(fb if fb is not None else el))
            elif local(el) == 'oMathPara':
                h, s = omml.math_to_mathml(el)
                out.append(f'<div class="p">{h}</div>')
        return ''.join(out)


def convert(path):
    d = Doc(path)
    body = d.doc.find(w('body'))
    html = d.blocks(body)
    return {'html': html, 'text': '\n'.join(d.text)}
