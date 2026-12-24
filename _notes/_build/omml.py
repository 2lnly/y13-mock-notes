"""Convert Office Math (OMML) elements to MathML strings (browser-native rendering)."""
import unicodedata
from html import escape

M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
A = 'http://schemas.openxmlformats.org/drawingml/2006/main'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'


def q(tag, ns=M):
    return '{%s}%s' % (ns, tag)


def local(el):
    t = el.tag
    return t.split('}', 1)[1] if isinstance(t, str) and '}' in t else t


def val(el, path, default=None):
    """read m:val of a child property element like naryPr/chr"""
    if el is None:
        return default
    cur = el
    for p in path.split('/'):
        cur = cur.find(q(p))
        if cur is None:
            return default
    v = cur.get(q('val'))
    return default if v is None else v


ACCENTS = {
    '\u0302': '^', '\u0303': '~', '\u0304': '\u00af', '\u0305': '\u00af', '\u0306': '\u02d8',
    '\u0307': '\u02d9', '\u0308': '\u00a8', '\u030c': '\u02c7', '\u0301': '\u00b4', '\u0300': '`',
    '\u20d7': '\u2192', '\u20d6': '\u2190', '\u20e1': '\u2194', '\u20d1': '\u21c0', '\u20d0': '\u21bc',
}

OPS = set('+-=<>±∓×÷·∙∘∗/\\|()[]{}⟨⟩,;:!?∑∏∫∮∂∇√∞≈≠≤≥≡∝→←↔⇒⇔↑↓∈∉⊂⊃∪∩∧∨¬∀∃%′″‴°…⋯−–—~^_\'"&@#*')


def _style_of(ch):
    """detect bold/italic from Unicode math alphanumeric names."""
    try:
        n = unicodedata.name(ch)
    except ValueError:
        return None
    if not n.startswith('MATHEMATICAL') and ch != '\u210e':
        return None
    if ch == '\u210e':
        return 'i'
    b = 'BOLD' in n
    i = 'ITALIC' in n
    return ('b' if b else '') + ('i' if i else '') or 'p'


def _norm(s):
    return unicodedata.normalize('NFKC', s)


def tokens(text, sty=None, nor=False, color=None):
    """split a run's text into mi/mn/mo/mtext tokens."""
    out = []
    cstyle = f' class="c" style="--c:{color}"' if color else ''
    if nor:
        return f'<mtext{cstyle}>{escape(text)}</mtext>'
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == ' ' or ch == '\u00a0':
            j = i
            while j < n and text[j] in ' \u00a0':
                j += 1
            out.append(f'<mspace width="{0.27 * (j - i):.2f}em"/>')
            i = j
            continue
        nch = _norm(ch)
        if nch.isdigit() or (nch == '.' and i + 1 < n and _norm(text[i + 1]).isdigit()):
            j = i
            while j < n and (_norm(text[j]).isdigit() or (_norm(text[j]) in '.,' and j + 1 < n and _norm(text[j + 1]).isdigit())):
                j += 1
            st = _style_of(text[i]) or ''
            css = (['font-weight:bold'] if 'b' in st else []) + ([f'--c:{color}'] if color else [])
            cls = ' class="c"' if color else ''
            s = f' style="{";".join(css)}"' if css else ''
            out.append(f'<mn{cls}{s}>{escape(_norm(text[i:j]))}</mn>')
            i = j
            continue
        if nch.isalpha():
            j = i
            while j < n and _norm(text[j]).isalpha() and not _norm(text[j]).isdigit():
                j += 1
            word = text[i:j]
            st = sty
            if st is None:
                st = _style_of(word[0]) or ('i' if not all(ord(c) < 128 for c in word) else 'i')
            css = []
            if 'b' in st:
                css.append('font-weight:bold')
            normal = _norm(word)
            # single-letter mi is auto-italic; make explicit either way
            if 'i' in st:
                css.append('font-style:italic')
                mv = '' if len(normal) == 1 else ''
            else:
                css.append('font-style:normal')
                mv = ' mathvariant="normal"' if len(normal) == 1 else ''
            cls = ''
            if color:
                css.append(f'--c:{color}')
                cls = ' class="c"'
            out.append(f'<mi{mv}{cls} style="{";".join(css)}">{escape(normal)}</mi>')
            i = j
            continue
        # operator / other symbol
        out.append(f'<mo{cstyle}>{escape(_norm(ch) if len(_norm(ch)) == 1 else ch)}</mo>')
        i += 1
    return ''.join(out)


def run_color(r, color_fn):
    if color_fn is None:
        return None
    rpr = r.find(q('rPr', A))
    if rpr is None:
        return None
    return color_fn(rpr)


def conv_children(el, color_fn=None):
    return ''.join(conv(c, color_fn) for c in el)


def row(el, color_fn=None):
    if el is None:
        return '<mrow></mrow>'
    return '<mrow>' + conv_children(el, color_fn) + '</mrow>'


def conv(el, color_fn=None):
    if not isinstance(el.tag, str):
        return ''
    t = local(el)
    ns = el.tag.split('}')[0][1:] if '}' in el.tag else ''
    if ns != M:
        # non-math children (e.g. a:rPr, w:rPr, w:bookmarkStart) are ignored;
        # but recurse into ins/del/smartTag wrappers in docx
        if t in ('ins', 'smartTag', 'customXml', 'sdt', 'sdtContent', 'hyperlink'):
            return conv_children(el, color_fn)
        return ''
    C = lambda name: el.find(q(name))
    R = lambda name: row(el.find(q(name)), color_fn)

    if t in ('oMath', 'e', 'num', 'den', 'sub', 'sup', 'deg', 'lim', 'fName', 'box', 'borderBox', 'phant', 'argPr'):
        if t in ('box', 'borderBox', 'phant'):
            inner = R('e')
            if t == 'borderBox':
                return f'<mrow style="border:1px solid currentColor;padding:1px 3px">{inner}</mrow>'
            if t == 'phant':
                return f'<mrow style="visibility:hidden">{inner}</mrow>'
            return inner
        return '<mrow>' + conv_children(el, color_fn) + '</mrow>'
    if t == 'r':
        rpr = C('rPr')
        sty = val(rpr, 'sty')
        nor = rpr is not None and rpr.find(q('nor')) is not None
        txt = ''.join((x.text or '') for x in el.iter(q('t')))
        # line breaks inside math runs
        color = run_color(el, color_fn)
        return tokens(txt, sty, nor, color)
    if t == 'f':
        typ = val(C('fPr'), 'type', 'bar')
        num, den = R('num'), R('den')
        if typ in ('lin', 'skw'):
            return f'<mrow>{num}<mo>/</mo>{den}</mrow>'
        if typ == 'noBar':
            return f'<mfrac linethickness="0">{num}{den}</mfrac>'
        return f'<mfrac>{num}{den}</mfrac>'
    if t == 'sSup':
        return f'<msup>{R("e")}{R("sup")}</msup>'
    if t == 'sSub':
        return f'<msub>{R("e")}{R("sub")}</msub>'
    if t == 'sSubSup':
        return f'<msubsup>{R("e")}{R("sub")}{R("sup")}</msubsup>'
    if t == 'sPre':
        return f'<mmultiscripts>{R("e")}<mprescripts/>{R("sub")}{R("sup")}</mmultiscripts>'
    if t == 'rad':
        pr = C('radPr')
        hide = val(pr, 'degHide') in ('1', 'on', 'true')
        deg = C('deg')
        if hide or deg is None or len([c for c in deg if local(c) != 'ctrlPr']) == 0:
            return f'<msqrt>{R("e")}</msqrt>'
        return f'<mroot>{R("e")}{R("deg")}</mroot>'
    if t == 'd':
        pr = C('dPr')
        beg = val(pr, 'begChr', '(')
        end = val(pr, 'endChr', ')')
        sep = val(pr, 'sepChr', '|')
        es = [row(e, color_fn) for e in el.findall(q('e'))]
        inner = f'<mo>{escape(sep)}</mo>'.join(es)
        b = f'<mo fence="true">{escape(beg)}</mo>' if beg else ''
        e = f'<mo fence="true">{escape(end)}</mo>' if end else ''
        return f'<mrow>{b}{inner}{e}</mrow>'
    if t == 'nary':
        pr = C('naryPr')
        ch = val(pr, 'chr', '\u222b')
        loc = val(pr, 'limLoc', 'subSup' if ch in '\u222b\u222c\u222d\u222e' else 'undOvr')
        subh = val(pr, 'subHide') in ('1', 'on', 'true')
        suph = val(pr, 'supHide') in ('1', 'on', 'true')
        op = f'<mo largeop="true">{escape(ch)}</mo>'
        sub, sup = R('sub'), R('sup')
        if subh and suph:
            base = op
        elif loc == 'undOvr':
            if subh:
                base = f'<mover>{op}{sup}</mover>'
            elif suph:
                base = f'<munder>{op}{sub}</munder>'
            else:
                base = f'<munderover>{op}{sub}{sup}</munderover>'
        else:
            if subh:
                base = f'<msup>{op}{sup}</msup>'
            elif suph:
                base = f'<msub>{op}{sub}</msub>'
            else:
                base = f'<msubsup>{op}{sub}{sup}</msubsup>'
        return f'<mrow>{base}{R("e")}</mrow>'
    if t == 'acc':
        ch = val(C('accPr'), 'chr', '\u0302')
        ch = ACCENTS.get(ch, ch)
        return f'<mover accent="true">{R("e")}<mo>{escape(ch)}</mo></mover>'
    if t == 'bar':
        pos = val(C('barPr'), 'pos', 'bot')
        if pos == 'top':
            return f'<mover accent="true">{R("e")}<mo>\u00af</mo></mover>'
        return f'<munder accentunder="true">{R("e")}<mo>_</mo></munder>'
    if t == 'groupChr':
        pr = C('groupChrPr')
        ch = val(pr, 'chr', '\u23df')
        pos = val(pr, 'pos', 'bot')
        tag = 'mover' if pos == 'top' else 'munder'
        return f'<{tag}>{R("e")}<mo>{escape(ch)}</mo></{tag}>'
    if t == 'limLow':
        return f'<munder>{R("e")}{R("lim")}</munder>'
    if t == 'limUpp':
        return f'<mover>{R("e")}{R("lim")}</mover>'
    if t == 'func':
        return f'<mrow>{R("fName")}<mo>\u2061</mo>{R("e")}</mrow>'
    if t == 'eqArr':
        rows = ''.join(f'<mtr><mtd>{row(e, color_fn)}</mtd></mtr>' for e in el.findall(q('e')))
        return f'<mtable columnalign="left">{rows}</mtable>'
    if t == 'm':
        rows = []
        for mr in el.findall(q('mr')):
            rows.append('<mtr>' + ''.join(f'<mtd>{row(e, color_fn)}</mtd>' for e in mr.findall(q('e'))) + '</mtr>')
        return f'<mtable>{"".join(rows)}</mtable>'
    if t in ('ctrlPr', 'fPr', 'dPr', 'naryPr', 'accPr', 'barPr', 'radPr', 'sSupPr', 'sSubPr', 'sSubSupPr',
             'sPrePr', 'funcPr', 'groupChrPr', 'limLowPr', 'limUppPr', 'eqArrPr', 'mPr', 'boxPr',
             'borderBoxPr', 'phantPr', 'oMathParaPr', 'rPr'):
        return ''
    if t == 'oMathPara':
        return ''.join(conv(c, color_fn) for c in el)
    # unknown container: recurse
    return conv_children(el, color_fn)


def plain_text(el):
    """linear text form of an equation for search / labels (x^2, a/b, x_1, √(x))."""
    t = local(el)
    ns = el.tag.split('}')[0][1:] if isinstance(el.tag, str) and '}' in el.tag else ''
    if ns != M:
        return ''
    P = lambda name: ''.join(plain_text(c) for c in el.find(q(name))) if el.find(q(name)) is not None else ''
    wrap = lambda s: s if len(s) <= 1 else '(' + s + ')'
    if t == 'r':
        return _norm(''.join((x.text or '') for x in el.iter(q('t'))))
    if t == 'sSup':
        return P('e') + '^' + wrap(P('sup'))
    if t == 'sSub':
        return P('e') + '_' + wrap(P('sub'))
    if t == 'sSubSup':
        return P('e') + '_' + wrap(P('sub')) + '^' + wrap(P('sup'))
    if t == 'f':
        return wrap(P('num')) + '/' + wrap(P('den'))
    if t == 'rad':
        d = P('deg')
        return ('√' if not d else d + '√') + '(' + P('e') + ')'
    if t == 'd':
        pr = el.find(q('dPr'))
        beg = val(pr, 'begChr', '(')
        end = val(pr, 'endChr', ')')
        return beg + val(pr, 'sepChr', '|').join(''.join(plain_text(c) for c in e) for e in el.findall(q('e'))) + end
    if t == 'nary':
        ch = val(el.find(q('naryPr')), 'chr', '\u222b')
        return ch + P('e')
    if t in ('ctrlPr', 'rPr') or t.endswith('Pr'):
        return ''
    if t == 'eqArr':
        return '; '.join(''.join(plain_text(c) for c in e) for e in el.findall(q('e')))
    return ''.join(plain_text(c) for c in el)


def math_to_mathml(el, color_fn=None):
    """el: m:oMathPara or m:oMath. returns (html, plain_text)."""
    plain = plain_text(el) if local(el) == 'oMath' else ' '.join(plain_text(om) for om in el.findall(q('oMath')))
    if local(el) == 'oMathPara':
        parts = []
        for om in el.findall(q('oMath')):
            parts.append('<math display="block">' + row(om, color_fn) + '</math>')
        return ''.join(parts), plain
    return '<math>' + row(el, color_fn) + '</math>', plain
