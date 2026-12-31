"""CS exam question bank page (_notes/p/cs/questions.html).

Practice questions for every CS syllabus statement, worded with the IB command terms, each with a mark-scheme-style
answer taken from the class slides (keywords highlighted).

  * questions/statements.json  the official syllabus statements (code, wording, HL)
  * questions/<subtopic>.json  the questions, one file per subtopic (A1.1.json ...): a list of
        {statement, command, marks, question, context?, answer: [points], answer_note?, sources?: ["CPU 6-7", ...],
         beyond_slides?}
    Text uses ==keyword== for highlighted keywords, `code`, ``` code blocks and | markdown | tables |.

build.py calls build() on a full build.  Run on its own:  python questions.py
"""
import os, re, json, html, glob, hashlib
from collections import Counter
from common import OUT, file_id

esc = html.escape
HERE = os.path.dirname(os.path.abspath(__file__))
QDIR = os.path.join(HERE, 'questions')

# official glossary (IB Computer Science guide, first assessment 2027): term -> (objective level, meaning)
TERMS = {
    'Define': (1, 'Give the precise meaning of a word, phrase, concept or physical quantity.'),
    'Label': (1, 'Add labels to a diagram.'),
    'List': (1, 'Give a sequence of brief answers with no explanation.'),
    'State': (1, 'Give a specific name, value or other brief answer without explanation or calculation.'),
    'Calculate': (2, 'Obtain a numerical answer showing the relevant stages in the working.'),
    'Describe': (2, 'Give a detailed account.'),
    'Distinguish': (2, 'Make clear the differences between two or more concepts or items.'),
    'Estimate': (2, 'Obtain an approximate value.'),
    'Identify': (2, 'Provide an answer from a number of possibilities.'),
    'Outline': (2, 'Give a brief account or summary.'),
    'Trace': (2, 'Follow and record the actions of an algorithm.'),
    'Compare': (3, 'Give an account of the similarities between two (or more) items or situations, referring to both (all) of them throughout.'),
    'Compare and contrast': (3, 'Similarities and differences. Not in the glossary; used only by syllabus statement A2.2.3.'),
    'Construct': (3, 'Display information in a diagrammatic or logical form.'),
    'Deduce': (3, 'Reach a conclusion from the information given.'),
    'Discuss': (3, 'Offer a considered and balanced review that includes a range of arguments, factors or hypotheses. '
                   'Opinions or conclusions should be presented clearly and supported by appropriate evidence.'),
    'Evaluate': (3, 'Make an appraisal by weighing up the strengths and limitations.'),
    'Explain': (3, 'Give a detailed account including reasons or causes.'),
    'Justify': (3, 'Give valid reasons or evidence to support an answer or conclusion.'),
    'Sketch': (3, 'Represent by means of a diagram or graph (labelled as appropriate). The sketch should give a general idea '
                  'of the required shape or relationship, and should include relevant features.'),
    'Suggest': (3, 'Propose a solution, hypothesis or other possible answer.'),
    'To what extent': (3, 'Consider the merits or otherwise of an argument or concept. Opinions and conclusions should be '
                          'presented clearly and supported with appropriate evidence and sound argument.'),
}


def code_key(c):
    return [c[0]] + [int(x) for x in re.findall(r'\d+', c)]


def load():
    stmts = json.load(open(os.path.join(QDIR, 'statements.json'), encoding='utf-8'))
    qs = []
    for p in sorted(glob.glob(os.path.join(QDIR, '[AB][0-9].[0-9]*.json')), key=lambda p: code_key(os.path.basename(p))):
        qs += json.load(open(p, encoding='utf-8'))
    return stmts, qs


AUDIO_DIR = os.path.join(HERE, 'audio')  # spoken scripts (qaudio.py renders them)


def audio_base():
    """where the question audio is served from, relative to p/cs/ or a full URL: _build/audio_base.txt, else the local
    render folder <school>/cs-audio/ (fine for opening the site from disk; on the web it needs real hosting)"""
    f = os.path.join(HERE, 'audio_base.txt')
    if os.path.exists(f):
        b = open(f).read().strip()
        if b:
            return b if b.endswith('/') else b + '/'
    return '../../../cs-audio/'


def load_audio():
    """question key -> spoken script entry (only questions that have audio)"""
    out = {}
    for p in sorted(glob.glob(os.path.join(AUDIO_DIR, '*.json'))):
        try:
            for e in json.load(open(p, encoding='utf-8')):
                if not e.get('skip') and e.get('pts'):
                    out[e['k']] = e
        except Exception as ex:
            print('  questions: could not read', os.path.basename(p), ex)
    return out


def audio_lengths():
    """question key -> (question seconds, answer seconds) from the rendered audio's index.json (for the time estimates)"""
    f = os.path.join(HERE, '..', '..', 'cs-audio', 'index.json')
    try:
        return {k: (v['q'], v['a']) for k, v in json.load(open(f, encoding='utf-8')).items()}
    except Exception:
        return {}


def counts():
    """statement code -> number of questions (for links from the syllabus page)"""
    try:
        return Counter(q['statement'] for q in load()[1])
    except Exception:
        return Counter()


# ---------------------------------------------------------------- a little markdown
def inline(t):
    parts = re.split(r'(`[^`\n]+`)', t)
    out = []
    for p in parts:
        if len(p) > 1 and p.startswith('`') and p.endswith('`'):
            out.append(f'<code>{esc(p[1:-1])}</code>')
            continue
        s = esc(p)
        s = re.sub(r'==(.+?)==', r'<mark>\1</mark>', s)
        s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
        out.append(s)
    return ''.join(out)


def plain(t):
    return re.sub(r'\s+', ' ', re.sub(r'==|\*\*|`|\|', ' ', t)).strip()


def table(lines):
    rows = [[c.strip() for c in ln.strip().strip('|').split('|')] for ln in lines]
    rows = [r for r in rows if not all(re.fullmatch(r':?-{2,}:?', c) for c in r if c)]
    if not rows:
        return ''
    head, *rest = rows
    th = ''.join(f'<th>{inline(c)}</th>' for c in head)
    tb = ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in rest)
    return f'<div class="qtbl"><table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>'


def block(t):
    """multi-line text -> html (``` code blocks, | tables |, paragraphs, - bullet lines)"""
    out, lines, i = [], t.split('\n'), 0
    para = []

    def flush():
        if para:
            out.append('<p>' + '<br>'.join(inline(x) for x in para) + '</p>')
            para.clear()
    while i < len(lines):
        ln = lines[i]
        if ln.strip().startswith('```'):
            flush()
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith('```'):
                j += 1
            out.append(f'<pre class="qcode"><code>{esc(chr(10).join(lines[i + 1:j]))}</code></pre>')
            i = j + 1
            continue
        if ln.strip().startswith('|') and ln.strip().endswith('|') and ln.count('|') >= 3:
            flush()
            j = i
            while j < len(lines) and lines[j].strip().startswith('|'):
                j += 1
            out.append(table(lines[i:j]))
            i = j
            continue
        if not ln.strip():
            flush()
        else:
            para.append(ln)
        i += 1
    flush()
    return ''.join(out)


def answer_item(t):
    if '\n' in t.strip() or t.strip().startswith('|') or t.strip().startswith('```'):
        return f'<li class="blk">{block(t)}</li>'
    return f'<li>{inline(t)}</li>'


def _ic(d):
    return f'<svg viewBox="0 0 24 24" aria-hidden="true"><path d="{d}" fill="currentColor"/></svg>'


PLAYER = (
    '<div class="qplayer" hidden><div class="qpbar"><i></i></div><div class="qprow">'
    f'<button type="button" class="qpprev" title="Previous question" aria-label="Previous question">{_ic("M6 5h2v14H6zM20 5v14L9 12z")}</button>'
    f'<button type="button" class="qptog" title="Play or pause" aria-label="Play or pause"><span class="ip">{_ic("M7 4v16l13-8z")}</span>'
    f'<span class="ipa">{_ic("M6 4h4v16H6zM14 4h4v16h-4z")}</span></button>'
    f'<button type="button" class="qpnext" title="Next question" aria-label="Next question">{_ic("M16 5h2v14h-2zM4 5v14l11-7z")}</button>'
    '<div class="qpinfo"><a class="qpnow" href="#"></a><span class="qpphase"></span></div>'
    '<button type="button" class="qpskip" hidden>Skip thinking</button>'
    '<button type="button" class="qpclose" title="Stop and close" aria-label="Stop and close">×</button></div>'
    '<div class="qpopts"><label>Thinking time <select class="qpthink">'
    '<option value="0">none</option><option value="15">15 s</option><option value="30">30 s</option><option value="45">45 s</option>'
    '<option value="60">1 min</option><option value="90">1.5 min</option><option value="120">2 min</option></select></label>'
    '<label class="qpfollow"><input type="checkbox" checked> Follow on the page</label>'
    '<button type="button" class="qpset">Change questions</button>'
    '<span class="qppos"></span></div></div>')

THINK_OPTS = ('<option value="0">none</option><option value="15">15 s</option><option value="30">30 s</option><option value="45">45 s</option>'
              '<option value="60">1 min</option><option value="90">1.5 min</option><option value="120">2 min</option>')
LEVELS = ((1, 'recall'), (2, 'apply'), (3, 'analyse and evaluate'))


def mark_group(m):
    return str(m) if m <= 4 else '5-6' if m <= 6 else '7+'


def listen_setup(tree, term_au, mark_au):
    """the Listen panel: which topics / subtopics, command terms and marks, order, how many, thinking time"""
    chev = _ic('M9 6l6 6-6 6-1.4-1.4L12.2 12 7.6 7.4z')
    tl = []
    for tcode, tn, subs in tree:
        sl = ''.join(f'<li><label class="qlsck"><input type="checkbox" data-s="{s}" checked><span><b>{s}</b> {esc(n)}</span></label>'
                     f'<span class="qlsn"></span></li>' for s, n in subs)
        tl.append(f'<li class="qlst"><div class="qlsrow"><button type="button" class="qlsexp" aria-expanded="false" '
                  f'aria-label="Show the subtopics of {tcode}" title="Pick subtopics">{chev}</button>'
                  f'<label class="qlsck"><input type="checkbox" data-t="{tcode}" checked><span><b>{tcode}</b> {esc(tn)}</span></label>'
                  f'<span class="qlsn"></span></div><ul class="qlssubs" hidden>{sl}</ul></li>')
    lv = []
    for n, name in LEVELS:
        ts = sorted((t for t in term_au if TERMS.get(t, (3,))[0] == n), key=lambda t: (-term_au[t], t))
        if ts:
            lv.append(f'<div class="qlslv"><button type="button" class="qlslvb" data-lv="{n}" title="Turn every level {n} term on, or off if they are all on">'
                      f'Level {n} <span>{name}</span></button><div class="chips">'
                      + ''.join(f'<label class="chip"><input type="checkbox" value="{esc(t)}" data-lv="{n}" checked><span>{esc(t)}</span></label>' for t in ts)
                      + '</div></div>')
    mk = ''.join(f'<label class="chip"><input type="checkbox" value="{g}" checked><span>{g}</span></label>'
                 for g in sorted(mark_au, key=lambda g: int(g.split('-')[0].rstrip('+'))))
    return (
        '<dialog class="qlset" aria-labelledby="qlsT"><div class="qlsin">'
        '<div class="qlshd"><h2 id="qlsT">Listen to questions</h2><button type="button" class="qlsx" aria-label="Close">×</button></div>'
        '<p class="qlsintro">Each question is read out, then you get thinking time, then a chime, the answer and why it is the answer.</p>'
        '<div class="qlsres" hidden><div><b>Carry on where you stopped</b><span class="qlsrest"></span></div>'
        '<button type="button" class="qlscont">Carry on</button></div>'
        '<section class="qlsec"><h3>Topics</h3>'
        '<div class="qlsrow qlsall"><label class="qlsck"><input type="checkbox" class="qlsa" checked><span><b>Everything</b></span></label>'
        '<span class="qlsn"></span></div>'
        f'<ul class="qlstree">{"".join(tl)}</ul>'
        '<p class="qlshint">Tap the arrow next to a topic to pick single subtopics.</p></section>'
        '<section class="qlsec"><h3>Order and length</h3><div class="qlsgrid">'
        '<div class="qlsord" role="radiogroup" aria-label="Order">'
        '<label><input type="radio" name="qlsord" value="rand" checked><span>Random order</span></label>'
        '<label><input type="radio" name="qlsord" value="seq"><span>Syllabus order</span></label></div>'
        '<label class="qlsf">How many <select class="qlscount"><option value="0">All of them</option><option value="5">5</option>'
        '<option value="10">10</option><option value="20">20</option><option value="30">30</option><option value="50">50</option>'
        '<option value="100">100</option></select></label>'
        f'<label class="qlsf">Thinking time <select class="qlsthink">{THINK_OPTS}</select></label></div></section>'
        '<section class="qlsec"><h3>Command terms</h3>'
        f'{"".join(lv)}</section>'
        '<section class="qlsec"><h3>Marks</h3>'
        f'<div class="chips qlsmk">{mk}</div></section>'
        '<section class="qlsec"><h3>Only these</h3><div class="qlsonly">'
        '<label class="qlsck"><input type="checkbox" class="qlsnohl"><span>Leave out HL-only statements</span></label>'
        '<div class="qlsfr"><label class="qlsck"><input type="checkbox" class="qlsfresh"><span>Skip questions I\'ve already heard</span></label>'
        '<span class="qlsheard"></span></div>'
        '<label class="qlsf">Your progress <select class="qlsprog"><option value="">Any</option><option value="none">Not answered yet</option>'
        '<option value="notfull">Not full marks yet</option><option value="tried">Answered</option></select></label>'
        '<label class="qlsf qlswf">Containing the words <input type="search" class="qlswords" placeholder="for example: TCP"></label>'
        '</div></section>'
        '<div class="qlsft"><span class="qlssum"></span><button type="button" class="qlsgo">Start</button></div>'
        '</div></dialog>')


# ---------------------------------------------------------------- page
def build(items, page, search_files=None, search_entries=None):
    import syllabus as sy
    stmts, qs = load()
    if not qs:
        print('  questions: none yet')
        return 0
    by_rel = {it['rel']: it for it in items}
    sname = {s: n for _, _, subs in sy.TOPICS for s, n in subs}
    tname = {t: n for t, n, _ in sy.TOPICS}
    known = {s['code'] for s in stmts}

    def src_link(s):
        m = re.match(r'^\s*([A-Za-z0-9_]+/?)\s*(.*)$', s)
        alias, rest = (m.group(1), m.group(2).strip()) if m else (s, '')
        path = sy.F.get(alias)
        it = by_rel.get('cs/' + path) if path and not path.endswith('/') else None
        if not it:
            return f'<span>{esc(s)}</span>'
        first = re.match(r'\d+', rest)
        anchor = f'#s{first.group(0)}' if first and it['type'] == 'slides' else ''
        what = ('slide' + ('s' if re.search(r'[-,]', rest) else '') + ' ' + rest.replace('-', '–')) if rest and it['type'] == 'slides' else rest
        return (f'<a href="{it["id"].split("/", 1)[1]}.html{anchor}"><span class="ic t-{it["type"]}">{sy.ICON[it["type"]]}</span>'
                f'{esc(it["title"])}{(" · " + esc(what)) if what else ""}</a>')

    by_stmt = {}
    bad = Counter()
    for q in qs:
        if q.get('statement') in known:
            by_stmt.setdefault(q['statement'], []).append(q)
        else:
            bad[q.get('statement')] += 1
    if bad:
        print('  questions: unknown statements', dict(bad))

    term_count = Counter(q['command'] for q in qs)
    audio = load_audio()
    alen = audio_lengths()
    term_au, mark_au, tree = Counter(), set(), []
    n_au = 0
    seen_keys = set()

    def qkey(q):
        # stable id for the answers a student saves in their browser: survives questions being added or reordered
        k = hashlib.md5((q['statement'] + '|' + q['question']).encode()).hexdigest()[:10]
        while k in seen_keys:
            k = hashlib.md5(k.encode()).hexdigest()[:10]
        seen_keys.add(k)
        return k
    toc, body, entries = [], [], []
    n_q = n_hl_q = 0
    for tcode in sorted({s['code'][:2] for s in stmts}, key=code_key):
        tst = [s for s in stmts if s['code'][:2] == tcode]
        subs_html, sub_toc = [], []
        tree.append((tcode, tname.get(tcode, ''), []))
        for scode in sorted({s['code'].rsplit('.', 1)[0] for s in tst}, key=code_key):
            arts = []
            for st in (s for s in tst if s['code'].rsplit('.', 1)[0] == scode):
                c, ql = st['code'], by_stmt.get(st['code'], [])
                hl = st['hl']
                cards = []
                for k, q in enumerate(ql, 1):
                    qid = f'{c}-q{k}'
                    n_q += 1
                    n_hl_q += hl
                    ctx = f'<div class="qctx">{block(q["context"])}</div>' if q.get('context') else ''
                    pts = ''.join(answer_item(a) for a in q['answer'])
                    note = f'<p class="anote">{inline(q["answer_note"])}</p>' if q.get('answer_note') else ''
                    beyond = '<span class="beyond" title="Part of this answer is not on the class slides">Not all from the slides</span>' \
                        if q.get('beyond_slides') else ''
                    srcs = ''.join(src_link(s) for s in q.get('sources', []))
                    srcs = f'<div class="qsrc"><span class="xl">From</span>{srcs}{beyond}</div>' if srcs or beyond else ''
                    term = q['command']
                    lvl = TERMS.get(term, (0, ''))[0]
                    key = qkey(q)
                    au = audio.get(key)
                    n_au += bool(au)
                    if au:
                        term_au[term] += 1
                        mark_au.add(mark_group(q['marks']))
                    aul = (f' data-au="{alen[key][0]:.1f} {alen[key][1]:.1f}"' if key in alen else ' data-au') if au else ''
                    why = (f'<p class="awhy"><b>Why:</b> {esc(re.sub(r"[{}]", "", au["why"]).removeprefix("Why:").strip())}</p>'
                           if au else '')
                    cards.append(
                        f'<article class="q" id="{qid}" data-cmd="{esc(term)}" data-k="{key}" data-m="{q["marks"]}"{aul}>'
                        f'<div class="qh"><a class="qn" href="#{qid}">Q{k}</a>'
                        f'<span class="cmd o{lvl}" title="{esc(TERMS.get(term, (0, ""))[1])}">{esc(term)}</span>'
                        f'<span class="mk">[{q["marks"]} mark{"s" if q["marks"] != 1 else ""}]</span></div>'
                        f'<div class="qt">{block(q["question"])}</div>{ctx}'
                        f'<details class="ans"><summary>Answer</summary><ul class="pts">{pts}</ul>{note}{why}{srcs}</details></article>')
                    entries.append([qid, f'{c} {term}: {plain(q["question"])[:140]}',
                                    plain(q['question'] + ' ' + q.get('context', '') + ' ' + ' '.join(q['answer']))])
                tc = Counter(q['command'] for q in ql)
                mix = ' · '.join(f'{t} {n}' for t, n in sorted(tc.items(), key=lambda x: (TERMS.get(x[0], (9,))[0], x[0])))
                hlb = '<span class="hlb">HL only</span>' if hl else ''
                none = '' if ql else '<p class="qnone">No questions for this statement yet.</p>'
                arts.append(f'<section class="qstmt{" hl" if hl else ""}" id="{c}"><div class="qsh"><a class="code" href="#{c}">{c}</a>'
                            f'<div><p class="stext">{esc(st["text"])}{hlb}</p><p class="qmix">{len(ql)} question{"" if len(ql) == 1 else "s"}'
                            f'{" · " + mix if mix else ""} · <a href="syllabus.html#{c}">statement &amp; slides</a></p></div></div>'
                            f'{"".join(cards)}{none}</section>')
            nsub = sum(len(by_stmt.get(s['code'], [])) for s in tst if s['code'].rsplit('.', 1)[0] == scode)
            sub_toc.append(f'<li><a href="#{scode}"><span class="n">{scode}</span><span class="l">{esc(sname.get(scode, ""))}'
                           f' <span class="qc">{nsub}</span></span></a></li>')
            tree[-1][2].append((scode, sname.get(scode, '')))
            subs_html.append(f'<section class="subtopic" id="{scode}"><h3>{scode} {esc(sname.get(scode, ""))}</h3>{"".join(arts)}</section>')
        toc.append(f'<li class="tt"><a href="#{tcode}"><span class="l">{tcode} {esc(tname.get(tcode, ""))}</span></a></li>' + ''.join(sub_toc))
        body.append(f'<section class="topic" id="{tcode}"><h2>{tcode} {esc(tname.get(tcode, ""))}</h2>{"".join(subs_html)}</section>')

    opts = ''.join(f'<option value="{esc(t)}">{esc(t)} ({term_count[t]})</option>'
                   for t in sorted(term_count, key=lambda t: (TERMS.get(t, (9,))[0], t)))
    rows = ''.join(f'<tr><td><b>{esc(t)}</b></td><td>{l}</td><td>{esc(d)}</td></tr>' for t, (l, d) in TERMS.items()
                   if t != 'Compare and contrast')
    guide = (
        '<details class="qguide"><summary>How the command terms work</summary>'
        '<p>Every question starts with an IB <b>command term</b>, which tells you how much to write. The official meanings below are from '
        'the IB Computer Science guide (first assessment 2027). Level 1 = recall, 2 = apply, 3 = analyse and evaluate.</p>'
        '<ul><li><b>Compare means similarities only.</b> For differences the IB uses <b>Distinguish</b>. "Compare and contrast" '
        '(similarities and differences) isn\'t in the glossary; only syllabus statement A2.2.3 uses it.</li>'
        '<li>A syllabus statement\'s command term shows how deep you need to go. So a "Describe" statement gets Define, State, Outline, '
        'Describe and Distinguish questions, and an "Explain" or "Evaluate" statement adds the higher terms.</li>'
        '<li>The marks show how many separate points the examiner wants, usually one point per mark.</li>'
        '<li>No questions ask you to write code or SQL. The theory behind it is here, with trace and "what is the output" questions.</li>'
        '<li><b>Answering:</b> press <b>Write your answer</b> under a question, then <b>Check my answer</b>. The mark scheme opens with a tick box '
        'on each point. The ticks start as a guess from the keywords you used: keywords you wrote turn green, missing ones are crossed out. '
        'Fix the ticks yourself, because the guess is only a word match and can\'t tell if your point is right. You can also just tick '
        'the points you said in your head or on paper.</li>'
        '<li>Your answers and marks are saved in this browser only. Use <b>Save to file</b> and <b>Load file</b> to move them to another device.</li>'
        '<li><b>Listening:</b> press <b>Listen</b> and pick what to hear: everything, whole topics or single subtopics, which command terms '
        'and marks, random or syllabus order, how many questions, and the thinking time. Each question is read out, then the thinking time '
        '(1 minute unless you change it), a chime, then the answer and why it is the answer. The play button on a question starts from '
        'there and carries on down the page. A few questions that need a screen (long code, diagrams) have no audio.</li></ul>'
        f'<div class="qtbl"><table><thead><tr><th>Term</th><th>Level</th><th>Meaning</th></tr></thead><tbody>{rows}</tbody></table></div>'
        '</details>')
    head = (f'<div class="dochead"><div class="kicker">Computer Science</div><h1>Exam question bank</h1>'
            f'<div class="meta">{n_q:,} questions on {len(by_stmt)} syllabus statements · answers from the class slides, '
            f'with the <mark>keywords</mark> highlighted</div></div>{guide}'
            '<div class="qprog"><div class="qpbar" aria-hidden="true"><i></i></div><span class="qpt">You haven\'t answered any questions yet.</span>'
            '<span class="qpbtns"><button type="button" class="qexp" title="Download your answers and marks as a file">Save to file</button>'
            '<label class="qimp" title="Load answers saved from another device">Load file<input type="file" accept=".json,application/json" hidden></label>'
            '<button type="button" class="qreset" title="Delete every saved answer and mark on this device">Clear all</button></span></div>'
            '<div class="sylbar qbar"><input type="search" class="sylfilter qfilter" placeholder="Filter questions…" aria-label="Filter questions">'
            f'<select class="qterm" aria-label="Command term"><option value="">All command terms</option>{opts}</select>'
            '<select class="qstat" aria-label="Your progress"><option value="">Any progress</option><option value="none">Not answered yet</option>'
            '<option value="tried">Answered</option><option value="notfull">Not full marks yet</option><option value="full">Full marks</option></select>'
            f'<label class="hltog"><input type="checkbox"> Hide HL only</label>'
            '<label class="anstog"><input type="checkbox"> Show all answers</label>'
            '<button type="button" class="qrand" title="Jump to a random question (answer hidden)">Random question</button>'
            + ('<button type="button" class="qlisten" title="Choose topics, order and thinking time, then listen">'
               '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 14v-2a8 8 0 0 1 16 0v2" fill="none" stroke="currentColor" stroke-width="2"/>'
               '<rect x="3" y="13" width="5" height="8" rx="2" fill="currentColor"/><rect x="16" y="13" width="5" height="8" rx="2" fill="currentColor"/></svg>'
               'Listen</button>' if n_au else '') +
            '<span class="sylcount"></span></div>')
    main = (f'<div class="layout has-toc"><aside class="toc syltoc"><ol>{"".join(toc)}</ol></aside>'
            f'<main class="main syl qbank" data-audio-base="{esc(audio_base())}">{head}{"".join(body)}<p class="sylnone" hidden>No questions match.</p></main></div>'
            + (PLAYER + listen_setup(tree, term_au, mark_au) if n_au else ''))
    root = '../../'
    crumbs = [f'<a href="{root}../index.html">Home</a>', f'<a href="{root}../index.html#cs">Computer Science</a>', '<b>Exam question bank</b>']
    out = page('CS exam question bank', root, main, crumbs, body_cls='sylpage qpage s-cs').replace('{TOOLS}', '')
    with open(os.path.join(OUT, 'p', 'cs', 'questions.html'), 'w', encoding='utf-8') as f:
        f.write(out)
    if search_files is not None:
        fi = len(search_files)
        search_files.append(['cs/questions', 'CS exam question bank', 'cs', '', 'questions'])
        for qid, label, text in entries:
            search_entries.append([fi, qid, label, text])
    print(f'  questions: {n_q} questions on {len(by_stmt)} of {len(stmts)} statements, {n_au} with audio')
    return n_q


if __name__ == '__main__':
    import sys
    sys.path.insert(0, HERE)
    import build as B
    its = []
    for rel in B.discover():
        typ = B.TYPE_OF.get(os.path.splitext(rel)[1].lower())
        if typ:
            its.append(dict(rel=rel, id=file_id(rel), type=typ, subject=rel.split('/')[0],
                            title=os.path.splitext(os.path.basename(rel))[0]))
    build(its, B.page)
