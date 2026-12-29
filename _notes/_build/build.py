"""Build the notes website: <school>/index.html + <school>/_notes/  (run rebuild.py, which calls this)"""
import os, sys, re, json, html, shutil, time, traceback
from urllib.parse import quote
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SRC, OUT, SCRATCH, file_id, slugify
import media, pptx2html, docx2html
import pymupdf
pymupdf.TOOLS.mupdf_display_errors(False)
from PIL import Image

esc = html.escape
SUBJECTS = [('physics', 'Physics'), ('cs', 'Computer Science'), ('econ', 'Economics')]
SUBJ_NAME = dict(SUBJECTS)
TYPE_OF = {'.pptx': 'slides', '.docx': 'doc', '.pdf': 'pdf', '.png': 'image', '.jpg': 'image', '.jpeg': 'image',
           '.gif': 'image', '.mp4': 'video', '.mov': 'video', '.txt': 'text', '.csv': 'text', '.json': 'text'}
TYPE_LABEL = {'slides': 'Slides', 'doc': 'Document', 'pdf': 'PDF', 'image': 'Image', 'video': 'Video', 'text': 'Text file'}
SKIP_EXT = {'.zip'}


def natkey(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', s)]


def url_path(rel_from_dir, target_abs):
    """relative URL from a directory to an absolute file path (each segment percent-encoded)."""
    r = os.path.relpath(target_abs, rel_from_dir)
    return '/'.join(quote(seg) for seg in r.split(os.sep))


# ---------------------------------------------------------------- discovery
def discover():
    files = []
    for key, _ in SUBJECTS:
        base = os.path.join(SRC, key)
        for root, dirs, fs in os.walk(base):
            dirs[:] = [d for d in dirs if not d.startswith('.')]
            for f in fs:
                ext = os.path.splitext(f)[1].lower()
                if f.startswith('.') or ext in SKIP_EXT:
                    continue
                rel = os.path.relpath(os.path.join(root, f), SRC).replace(os.sep, '/')
                files.append(rel)
    files.sort(key=lambda r: natkey(r))
    return files


# ---------------------------------------------------------------- page shell
def page(title, root, body, crumbs, extra_head='', body_cls=''):
    crumb_html = ' <span class="sep">/</span> '.join(crumbs)
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<link rel="stylesheet" href="{root}assets/style.css">
<script>window.NOTES_ROOT={json.dumps(root)};try{{var t=localStorage.getItem("notes-theme");if(t)document.documentElement.dataset.theme=t;var m=localStorage.getItem("notes-mode");if(m)document.documentElement.dataset.mode=m;}}catch(e){{}}</script>
{extra_head}
</head>
<body class="{body_cls}">
<header class="top">
  <button class="iconbtn tocbtn" aria-label="Contents" title="Contents">☰</button>
  <nav class="crumbs">{crumb_html}</nav>
  <div class="search"><input type="search" placeholder="Search all notes  ( / )" aria-label="Search all notes"><div class="results" hidden></div></div>
  <div class="tools">{{TOOLS}}<button class="iconbtn themebtn" title="Light / dark" aria-label="Toggle dark mode"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 0 0 18z" fill="currentColor"/></svg></button></div>
</header>
{body}
<div class="lightbox" hidden><button class="lb-close" aria-label="Close">×</button><button class="lb-prev" aria-label="Previous">‹</button><img alt=""><button class="lb-next" aria-label="Next">›</button><div class="lb-cap"></div></div>
<script src="{root}assets/app.js"></script>
</body>
</html>
'''


def crumbs_for(rel, root, title):
    parts = rel.split('/')
    out = [f'<a href="{root}../index.html">Home</a>',
           f'<a href="{root}../index.html#{parts[0]}">{esc(SUBJ_NAME[parts[0]])}</a>']
    for p in parts[1:-1]:
        out.append(f'<span>{esc(p)}</span>')
    out.append(f'<b>{esc(title)}</b>')
    return out


def prevnext_html(prev, nxt, root):
    def a(item, cls, arrow):
        if not item:
            return '<span></span>'
        return f'<a class="{cls}" href="{root}p/{item["id"]}.html"><small>{arrow}</small><span>{esc(item["title"])}</span></a>'
    return f'<nav class="prevnext">{a(prev, "prev", "← Previous")}{a(nxt, "next", "Next →")}</nav>'


# ---------------------------------------------------------------- converters
def build_slides(item, root, page_dir):
    rel = item['rel']
    res = pptx2html.convert(os.path.join(SRC, rel), item['id'])
    slides = res['slides']
    media_prefix = root + 'media/'
    sdir = os.path.join(OUT, 'slides', item['id'])
    toc, secs, index = [], [], []
    aspect = res['aspect']
    # words inside pictures / embedded objects / slide templates: add PowerPoint's own rendered text to search
    pdf_pages = []
    pdf = os.path.join(SCRATCH, 'pdf', rel[:-5] + '.pdf')
    tj = os.path.join(SCRATCH, 'pdftext', item['id'].replace('/', '__') + '.json')
    try:
        if os.path.exists(pdf) and (not os.path.exists(tj) or os.path.getmtime(pdf) > os.path.getmtime(tj)):
            pdf_pages = [pg.get_text() for pg in pymupdf.open(pdf)]
            os.makedirs(os.path.dirname(tj), exist_ok=True)
            with open(tj, 'w') as f:
                json.dump(pdf_pages, f)
        elif os.path.exists(tj):
            with open(tj) as f:
                pdf_pages = json.load(f)
    except Exception:
        pass
    tokre = re.compile(r'[a-z0-9]{3,}')
    for s in slides:
        n = s['num']
        if n <= len(pdf_pages):
            have = set(tokre.findall(s['text'].lower()))
            extra = []
            for line in pdf_pages[n - 1].split('\n'):
                ws = tokre.findall(line.lower())
                if ws and sum(w not in have for w in ws) / len(ws) > 0.5:
                    extra.append(line.strip())
            if extra:
                s['text'] += '\n' + ' '.join(extra)
        img = f'{root}slides/{item["id"]}/{n}.webp'
        has_img = os.path.exists(os.path.join(sdir, f'{n}.webp'))
        label = s['label'] or ''
        toc.append(f'<li><a href="#s{n}"><span class="n">{n}</span><span class="l">{esc(label) if label else "<i>(slide " + str(n) + ")</i>"}</span></a></li>')
        content = s['html'].replace('@MEDIA@', media_prefix)
        notes = s['notes'].replace('@MEDIA@', media_prefix)
        cls = 'slide' + (' noext' if s['empty'] else '') + (' composite' if s.get('composite') else '')
        thumb = (f'<a class="thumb" href="{img}" data-n="{n}"><img loading="lazy" src="{img}" alt="Slide {n}" '
                 f'style="aspect-ratio:{aspect:.4f}"></a>') if has_img else ''
        notes_html = f'<details class="notes" open><summary>Speaker notes</summary><div class="nbody">{notes}</div></details>' if notes else ''
        secs.append(f'<section class="{cls}" id="s{n}"><div class="shead"><a class="snum" href="#s{n}">Slide {n}</a></div>'
                    f'<div class="sbody"><div class="content">{content}</div>{thumb}</div>{notes_html}</section>')
        index.append([n, label, s['text']])
    if res['issues']:
        print('   issues:', res['issues'])
    meta = f'{len(slides)} slides · PowerPoint'
    toc_html = f'<aside class="toc"><div class="tochead"><input type="search" class="tocfilter" placeholder="Filter slides…" aria-label="Filter slides"></div><ol>{"".join(toc)}</ol></aside>'
    main = ''.join(secs)
    tools = ('<div class="seg" role="group" aria-label="View"><button data-mode="notes" title="Text with slide preview">Notes</button>'
             '<button data-mode="slides" title="Original slides only">Slides</button></div>')
    return dict(toc=toc_html, main=main, meta=meta, tools=tools, index=index, count=len(slides), body_cls='deck')


def build_doc(item, root, page_dir):
    res = docx2html.convert(os.path.join(SRC, item['rel']))
    content = res['html'].replace('@MEDIA@', root + 'media/')
    return dict(toc='', main=f'<article class="docx">{content}</article>', meta='Word document', tools='',
                index=[[0, '', res['text']]], count=None, body_cls='doc')


def build_pdf(item, root, page_dir):
    src = os.path.join(SRC, item['rel'])
    doc = pymupdf.open(src)
    pdir = os.path.join(OUT, 'pdfpages', item['id'])
    os.makedirs(pdir, exist_ok=True)
    secs, index, toc = [], [], []
    for i, pg in enumerate(doc, 1):
        out = os.path.join(pdir, f'{i}.webp')
        if not os.path.exists(out):
            zoom = 1500 / pg.rect.width
            pix = pg.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
            Image.frombytes('RGB', (pix.width, pix.height), pix.samples).save(out, 'WEBP', quality=80)
        text = pg.get_text().strip()
        img = f'{root}pdfpages/{item["id"]}/{i}.webp'
        first = next((l.strip() for l in text.split('\n') if l.strip()), '')
        toc.append(f'<li><a href="#p{i}"><span class="n">{i}</span><span class="l">{esc(first[:80]) or "<i>(page " + str(i) + ")</i>"}</span></a></li>')
        txt = f'<details class="ptext"><summary>Text on this page</summary><pre>{esc(text)}</pre></details>' if text else ''
        secs.append(f'<section class="pdfpage" id="p{i}"><div class="shead"><a class="snum" href="#p{i}">Page {i}</a></div>'
                    f'<a class="pimg" href="{img}" data-n="{i}"><img loading="lazy" src="{img}" alt="Page {i}" style="aspect-ratio:{pg.rect.width / pg.rect.height:.4f}"></a>{txt}</section>')
        index.append([i, first[:90], text])
    toc_html = (f'<aside class="toc"><div class="tochead"><input type="search" class="tocfilter" placeholder="Filter pages…"></div><ol>{"".join(toc)}</ol></aside>'
                if doc.page_count > 1 else '')
    return dict(toc=toc_html, main=''.join(secs), meta=f'{doc.page_count} page{"s" if doc.page_count != 1 else ""} · PDF',
                tools='', index=index, count=doc.page_count, body_cls='pdf')


def build_image(item, root, page_dir):
    u = url_path(page_dir, os.path.join(SRC, item['rel']))
    return dict(toc='', main=f'<figure class="solo"><a class="pimg" href="{u}" data-n="1"><img src="{u}" alt="{esc(item["title"])}"></a></figure>',
                meta='Image', tools='', index=[[0, '', item['title']]], count=None, body_cls='media')


def build_video(item, root, page_dir):
    u = url_path(page_dir, os.path.join(SRC, item['rel']))
    ext = os.path.splitext(item['rel'])[1].lower()
    mime = 'video/mp4' if ext == '.mp4' else 'video/quicktime'
    note = ('<p class="hint">If this .mov does not play in your browser, use “Open original file” above.</p>' if ext == '.mov' else '')
    return dict(toc='', main=f'<figure class="solo"><video controls preload="metadata"><source src="{u}" type="{mime}"><source src="{u}"></video></figure>{note}',
                meta='Video', tools='', index=[[0, '', item['title']]], count=None, body_cls='media')


def build_text(item, root, page_dir):
    with open(os.path.join(SRC, item['rel']), encoding='utf-8', errors='replace') as f:
        t = f.read()
    return dict(toc='', main=f'<pre class="textfile">{esc(t)}</pre>', meta='Text file', tools='',
                index=[[0, '', t]], count=None, body_cls='text')


BUILDERS = {'slides': build_slides, 'doc': build_doc, 'pdf': build_pdf, 'image': build_image, 'video': build_video, 'text': build_text}


# ---------------------------------------------------------------- index page
ICON = {'slides': '▦', 'doc': '¶', 'pdf': '⎙', 'image': '◩', 'video': '▶', 'text': '≡'}


def tree_of(items):
    root = {'dirs': {}, 'files': []}
    for it in items:
        parts = it['rel'].split('/')[1:-1]
        node = root
        for p in parts:
            node = node['dirs'].setdefault(p, {'dirs': {}, 'files': []})
        node['files'].append(it)
    return root


def count_files(node):
    return len(node['files']) + sum(count_files(d) for d in node['dirs'].values())


def render_tree(node, depth=0):
    out = []
    if node['files']:
        out.append('<ul class="files">')
        for it in sorted(node['files'], key=lambda i: natkey(i['title'])):
            meta = TYPE_LABEL[it['type']]
            if it.get('count'):
                meta = f'{it["count"]} {"slides" if it["type"] == "slides" else "pages"}'
            out.append(f'<li><a href="_notes/p/{it["id"]}.html"><span class="ic t-{it["type"]}">{ICON[it["type"]]}</span>'
                       f'<span class="fn">{esc(it["title"])}</span><span class="fm">{esc(meta)}</span></a></li>')
        out.append('</ul>')
    for name in sorted(node['dirs'], key=natkey):
        d = node['dirs'][name]
        side = re.search(r'student|presentation|padlet|group work|exercise', name, re.I)
        open_attr = ' open' if depth == 0 or (depth == 1 and not side) else ''
        out.append(f'<details class="folder d{depth}"{open_attr}><summary><span class="fold">{esc(name)}</span>'
                   f'<span class="cnt">{count_files(d)}</span></summary>{render_tree(d, depth + 1)}</details>')
    return ''.join(out)


def write_index(items, syllabus=None, questions=None):
    syllabus, questions = syllabus or {}, questions or {}
    cols = []
    for key, name in SUBJECTS:
        its = [i for i in items if i['subject'] == key]
        n_slides = sum(i.get('count') or 0 for i in its if i['type'] == 'slides')
        syl = (f'<a class="sylink" href="_notes/p/{key}/syllabus.html"><span>☑</span><span class="fn">Syllabus statements → the slides that explain them</span>'
               f'<span class="fm">{syllabus[key]}</span></a>') if syllabus.get(key) else ''
        if questions.get(key):
            syl += (f'<a class="sylink" href="_notes/p/{key}/questions.html"><span>?</span><span class="fn">Exam question bank: questions on every statement, with answers</span>'
                    f'<span class="fm">{questions[key]:,}</span></a>')
        cols.append(f'<section class="subject s-{key}" id="{key}"><div class="subhead"><h2>{esc(name)}</h2>'
                    f'<div class="subm">{len(its)} files · {n_slides:,} slides</div></div>{syl}{render_tree(tree_of(its))}</section>')
    total_slides = sum(i.get('count') or 0 for i in items if i['type'] == 'slides')
    body = f'''<main class="home">
<div class="hero"><h1>School Notes</h1><p>{len(items)} files · {total_slides:,} slides · Physics, Computer Science &amp; Economics</p></div>
<div class="subjects">{"".join(cols)}</div>
</main>'''
    out = page('School Notes', '_notes/', body, ['<b>School Notes</b>'], body_cls='homepage').replace('{TOOLS}', '')
    with open(os.path.join(SRC, 'index.html'), 'w') as f:
        f.write(out)


# ---------------------------------------------------------------- main
def main(only=None):
    t0 = time.time()
    os.makedirs(os.path.join(OUT, 'p'), exist_ok=True)
    os.makedirs(os.path.join(OUT, 'assets'), exist_ok=True)
    rels = discover()
    items = []
    for rel in rels:
        ext = os.path.splitext(rel)[1].lower()
        typ = TYPE_OF.get(ext)
        if not typ:
            print('skip (unknown type):', rel)
            continue
        items.append(dict(rel=rel, id=file_id(rel), type=typ, subject=rel.split('/')[0],
                          title=os.path.splitext(os.path.basename(rel))[0]))
    # order for prev/next within subject
    by_subject = {}
    for it in items:
        by_subject.setdefault(it['subject'], []).append(it)
    search_files, search_entries = [], []
    failures = []
    for it in items:
        sib = by_subject[it['subject']]
        k = sib.index(it)
        prev = sib[k - 1] if k > 0 else None
        nxt = sib[k + 1] if k + 1 < len(sib) else None
        page_path = os.path.join(OUT, 'p', it['id'] + '.html')
        page_dir = os.path.dirname(page_path)
        os.makedirs(page_dir, exist_ok=True)
        root = url_path(page_dir, OUT) + '/'
        if only and only not in it['rel']:
            continue
        t = time.time()
        try:
            r = BUILDERS[it['type']](it, root, page_dir)
        except Exception as e:
            traceback.print_exc()
            failures.append((it['rel'], str(e)))
            continue
        it['count'] = r['count']
        orig = url_path(page_dir, os.path.join(SRC, it['rel']))
        folder = ' / '.join(it['rel'].split('/')[1:-1])
        head = (f'<div class="dochead"><div class="kicker">{esc(SUBJ_NAME[it["subject"]])}{" · " + esc(folder) if folder else ""}</div>'
                f'<h1>{esc(it["title"])}</h1><div class="meta">{esc(r["meta"])} · '
                f'<a href="{orig}" target="_blank">Open original file ↗</a></div></div>')
        body = (f'<div class="layout{" has-toc" if r["toc"] else ""}">{r["toc"]}<main class="main">{head}{r["main"]}'
                f'{prevnext_html(prev, nxt, root)}</main></div>')
        out = page(it['title'], root, body, crumbs_for(it['rel'], root, it['title']), body_cls=r['body_cls'] + f' s-{it["subject"]}')
        out = out.replace('{TOOLS}', r['tools'])
        with open(page_path, 'w') as f:
            f.write(out)
        fi = len(search_files)
        search_files.append([it['id'], it['title'], it['subject'], folder, it['type']])
        for anchor, label, text in r['index']:
            text = re.sub(r'[ \t\u00a0]+', ' ', text or '')
            text = re.sub(r'\n\s*\n+', '\n', text).strip()
            search_entries.append([fi, anchor, label, text])
        print(f'{time.time() - t:5.1f}s  {it["type"]:6s} {it["rel"]}', flush=True)
    media.flush_vectors()
    miss = media.missing_vectors()
    if miss:
        print('  vector images not converted:', len(miss))
    if not only:
        try:
            import syllabus
            n_syl = syllabus.build(items, page, search_files, search_entries)
        except Exception as e:
            traceback.print_exc()
            failures.append(('cs syllabus page', str(e)))
            n_syl = 0
        try:
            import questions
            n_q = questions.build(items, page, search_files, search_entries)
        except Exception as e:
            traceback.print_exc()
            failures.append(('cs question bank', str(e)))
            n_q = 0
        write_index(items, {'cs': n_syl} if n_syl else {}, {'cs': n_q} if n_q else {})
        with open(os.path.join(OUT, 'assets', 'search-index.js'), 'w') as f:
            f.write('window.NOTES_FILES=' + json.dumps(search_files, ensure_ascii=False, separators=(',', ':')) + ';\n')
            f.write('window.NOTES_INDEX=' + json.dumps(search_entries, ensure_ascii=False, separators=(',', ':')) + ';\n')
    here = os.path.dirname(os.path.abspath(__file__))
    for a in ('style.css', 'app.js'):
        shutil.copy(os.path.join(here, a), os.path.join(OUT, 'assets', a))
    print(f'done in {time.time() - t0:.0f}s, failures: {failures}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
