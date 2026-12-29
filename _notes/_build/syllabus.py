"""CS syllabus page (_notes/p/cs/syllabus.html).

Every syllabus statement that appears on the CS slides ("Syllabus Content" slides), word for word,
with links to the slides that explain it.

  * The statement wording and its sub-points are read from the built slide pages, so they are exactly
    what is on the slides.
  * SLIDES below says which slides explain each statement (edit it if you add decks).
  * EXTRA lists quizzes, past papers, exercise files etc. for a statement, subtopic or topic.

build.py calls build() on a full build.  Run on its own:  python syllabus.py
"""
import os, re, html, json
from collections import defaultdict
from common import OUT, SRC, file_id

esc = html.escape

# ---------------------------------------------------------------- source files (relative to school/cs/)
F = {
    # A1.1
    'CPU': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.1_5 CPU_FDE.pptx',
    'GPU': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.2_3 GPU.pptx',
    'MEM': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.4_6 Primary memory.pptx',
    'SEC': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.7_8 Secondary Storage.pptx',
    'TC': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.7_8 Student presentations/A.1.1.5 Transform Coding.pptx',
    'CLOUD1': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.7_8 Student presentations/Computer Science SaaS vs PaaS vs IaaS.pptx',
    'HDD': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.7_8 Student presentations/HDD vs SSD.pptx',
    'RLE': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.7_8 Student presentations/RLE.pptx',
    'CLOUD2': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.7_8 Student presentations/Saas Paas Iaas.pptx',
    'CLOUD3': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.7_8 Student presentations/SaaS vs Paas vs IaaS actual.pptx',
    'SSDO': 'A1 Computer Fundamentals/A1.1 Computer Hardware/A1.1.7_8 Student presentations/SSD and Optical storage.pptx',
    # A1.2
    'ASCII': 'A1 Computer Fundamentals/A1.2 Data Representation/A1.2 ASCII Unicode.pptx',
    'DR': 'A1 Computer Fundamentals/A1.2 Data Representation/A1.2 Data Representation.pptx',
    'IMG': 'A1 Computer Fundamentals/A1.2 Data Representation/A1.2 Images_Audio.pptx',
    'LG': 'A1 Computer Fundamentals/A1.2 Data Representation/A1.2 Logic Gates.pptx',
    'VID': 'A1 Computer Fundamentals/A1.2 Data Representation/A1.2 Video.pptx',
    # A1.3
    'OS': 'A1 Computer Fundamentals/A1.3 Operating Systems and Control Systems/A1.3.1_3 OS.pptx',
    'INT': 'A1 Computer Fundamentals/A1.3 Operating Systems and Control Systems/A1.3.4_5 Interrupt_Multitasking.pptx',
    'CTRL': 'A1 Computer Fundamentals/A1.3 Operating Systems and Control Systems/A1.3.6_7 Control Systems.pptx',
    'AV': 'A1 Computer Fundamentals/A1.3 Operating Systems and Control Systems/AV.pptx',
    'CTRLRW': 'A1 Computer Fundamentals/A1.3 Operating Systems and Control Systems/Control Systems Real World Applications.pptx',
    'SCHED/': 'A1 Computer Fundamentals/A1.3 Operating Systems and Control Systems/Scheduling Algorithms/',
    # A1.4 + A1 revision
    'TR': 'A1 Computer Fundamentals/A1.4 Translators/A1.4 Translators.pptx',
    'A1REV': 'A1 Computer Fundamentals/Revision A1/A1 Revision Questions.docx',
    'A13QP': 'A1 Computer Fundamentals/Revision A1/A1.3 QP.pdf',
    'A13MS': 'A1 Computer Fundamentals/Revision A1/A1.3 MS.pdf',
    'CPUQ': 'A1 Computer Fundamentals/Revision A1/CPU and FDE Cycle Quiz - STUDENT.docx',
    'GPUQ': 'A1 Computer Fundamentals/Revision A1/GPU Quiz - STUDENT.docx',
    # A2
    'NET1': 'A2 Networks/A2_1_Network_Fundamentals_IB_2027.pptx',
    'NET2': 'A2 Networks/A2_2_Network_Architecture_IB_2027_2.pptx',
    'NET3': 'A2 Networks/A23_Data_Transmission.pptx',
    'NET4': 'A2 Networks/A24_Network_Security.pptx',
    'NET4B': 'A2 Networks/networkssecurity42.pptx',
    # A3
    'DBF': 'A3 Databases/A3.1 Database Fundamentals.pptx',
    'DBD': 'A3 Databases/A3.2 Database Design.pptx',
    'DBD2': 'A3 Databases/A3.2_2 Database Design.pptx',
    'SQL': 'A3 Databases/A3.3_1 Database ProgrammingNEW.pptx',
    'VIEW': 'A3 Databases/A3.3_2 Database View.pptx',
    'ALT': 'A3 Databases/A3.4 Alternative databases.pptx',
    'DIST': 'A3 Databases/A3.4_2 Distributed databases.pptx',
    'DM/': 'A3 Databases/A3.4 Data mining techniques/',
    # B1
    'CT': 'B1 Computational Thinking/B1 Computational Thinking.pptx',
    'CTX': 'B1 Computational Thinking/B1.1 CT exercises.docx',
    'FCX': 'B1 Computational Thinking/B1.1 Flowchart exercises.docx',
    # B2
    'PF': 'B2 Procedural Programming/B2.1 Programming Fundamentals.pptx',
    'PYX': 'B2 Procedural Programming/B2.1 2.3 Programming Intro Python.docx',
    'DS': 'B2 Procedural Programming/B2.2 Data Structures.pptx',
    'PC': 'B2 Procedural Programming/B2.3 Programming constructs.pptx',
    'PCX': 'B2 Procedural Programming/B2.3 Programming constructs exercises.docx',
    'BIGO': 'B2 Procedural Programming/B2.4 Big O.pptx',
    'SRCH': 'B2 Procedural Programming/B2.4 Search.pptx',
    'SORT': 'B2 Procedural Programming/B2.4 Sort.pptx',
    'REC': 'B2 Procedural Programming/B2.4 Recursion_HL.pptx',
    'FILE': 'B2 Procedural Programming/B2.5 File Processing/B2.5 File Processing.pptx',
    'FILEX/': 'B2 Procedural Programming/B2.5 File Processing/B2.5 ExerciseFiles/',
    'B2QP': 'B2 Procedural Programming/B2 questions_QP.docx',
    'B2MS': 'B2 Procedural Programming/B2 questions_MS.docx',
    # B3
    'OOP1': 'B3 OOP/B3.1 OOP single class.pptx',
    'OOP2': 'B3 OOP/B3.2 OOP HL.pptx',
    'DP': 'B3 OOP/B3_2 Design Patterns.pptx',
    'FARM': 'B3 OOP/OOP farm simulation - 2025.pptx',
    'CARP': 'B3 OOP/B3CarParkingTask_ANSWER.docx',
    'TREAS': 'B3 OOP/TreasureChestData.txt',
    # B4
    'LL': 'B4 ADT/B4_LinkedLists.pptx',
    'LLM': 'B4 ADT/B4_LinkedListsMore.pptx',
    'LLC': 'B4 ADT/B4_LinkedListsCoding.pptx',
    'BST': 'B4 ADT/B4_BinarySearchTrees.pptx',
    'BSTC': 'B4 ADT/B4_BinarySearchTreesCoding.pptx',
    'SETS': 'B4 ADT/B4_Sets.pptx',
    'LLX': 'B4 ADT/Linked List exercises+answers.docx',
    'BIKE': 'B4 ADT/LinkedList Scenario - Bike station.docx',
    'OD': 'B4 ADT/IBOptionD_2018.pdf',
    'ODMS': 'B4 ADT/IBOptionD_2018_MS.pdf',
    'ODPY': 'B4 ADT/May2018OptionD_PythonQs.docx',
}

# topic / subtopic names, as the slides and folders call them
TOPICS = [
    ('A1', 'Computer Fundamentals', [('A1.1', 'Computer Hardware and Operation'), ('A1.2', 'Data Representation and Computer Logic'),
                                     ('A1.3', 'Operating Systems and Control Systems'), ('A1.4', 'Translators')]),
    ('A2', 'Networks', [('A2.1', 'Network Fundamentals'), ('A2.2', 'Network Architecture'), ('A2.3', 'Data Transmission'),
                        ('A2.4', 'Network Security')]),
    ('A3', 'Databases', [('A3.1', 'Database Fundamentals'), ('A3.2', 'Database Design'),
                         ('A3.3', 'Database Programming'), ('A3.4', 'Alternative databases')]),
    ('B1', 'Computational Thinking', [('B1.1', 'Approaches to computational thinking')]),
    ('B2', 'Procedural Programming', [('B2.1', 'Programming fundamentals'), ('B2.2', 'Data structures'),
                                      ('B2.3', 'Programming constructs'), ('B2.4', 'Programming algorithms'), ('B2.5', 'File processing')]),
    ('B3', 'OOP', [('B3.1', 'Fundamentals of OOP (single class)'), ('B3.2', 'Fundamentals of OOP (Multiple classes)')]),
    ('B4', 'ADT', [('B4.1', 'Fundamentals of ADTs')]),
]

# statement -> slides that explain it: [(file, 'slide ranges')]; '*' = the whole deck
SLIDES = {
    'A1.1.1': [('CPU', '5-12,14-16')],
    'A1.1.2': [('GPU', '2-11')],
    'A1.1.3': [('GPU', '12-15')],
    'A1.1.4': [('MEM', '2-5')],
    'A1.1.5': [('CPU', '13-14'), ('MEM', '6-7')],
    'A1.1.6': [('MEM', '7-15')],
    'A1.1.7': [('SEC', '2-9'), ('HDD', '*'), ('SSDO', '*')],
    'A1.1.8': [('SEC', '11-14'), ('RLE', '*'), ('TC', '*')],
    'A1.1.9': [('SEC', '15-18'), ('CLOUD3', '*'), ('CLOUD1', '*'), ('CLOUD2', '*')],
    'A1.2.1': [('DR', '2-20')],
    'A1.2.2': [('ASCII', '2-7'), ('IMG', '2-21'), ('VID', '2-8')],
    'A1.2.3': [('LG', '2-6')],
    'A1.2.4': [('LG', '7-19')],
    'A1.2.5': [('LG', '20-23')],
    'A1.3.1': [('OS', '2-5')],
    'A1.3.2': [('OS', '6-13')],
    'A1.3.3': [('OS', '14-20')],
    'A1.3.4': [('INT', '7-16')],
    'A1.3.5': [('INT', '2-5'), ('OS', '22-24')],
    'A1.3.6': [('CTRL', '2-7')],
    'A1.3.7': [('CTRLRW', '*'), ('AV', '*')],
    'A1.4.1': [('TR', '2-10')],
    'A2.1.1': [('NET1', '3-11')],
    'A2.1.2': [('NET1', '12-23')],
    'A2.1.3': [('NET1', '24-46')],
    'A2.1.4': [('NET1', '47-67')],
    'A2.1.5': [('NET1', '68-73')],
    'A2.2.1': [('NET2', '3-15')],
    'A2.2.2': [('NET2', '16-19')],
    'A2.2.3': [('NET2', '20-26')],
    'A2.2.4': [('NET2', '27-47')],
    'A2.3.1': [('NET3', '3-13')],
    'A2.3.2': [('NET3', '14-26')],
    'A2.3.3': [('NET3', '27-33')],
    'A2.3.4': [('NET3', '34-47')],
    'A2.4.1': [('NET4', '3-9')],
    'A2.4.2': [('NET4', '10-39'), ('NET4B', '2-9')],
    'A2.4.3': [('NET4', '40-64'), ('NET4B', '10-35')],
    'A2.4.4': [('NET4B', '36-44')],
    'A3.1.1': [('DBF', '2-12')],
    'A3.2.1': [('DBD', '2-7')],
    'A3.2.2': [('DBD', '8-11')],
    'A3.2.3': [('DBD', '12-15')],
    'A3.2.4': [('DBD', '16-18')],
    'A3.2.5': [('DBD', '20-32'), ('DBD2', '2-3')],
    'A3.2.7': [('DBD2', '5-12')],
    'A3.3.1': [('SQL', '2-6')],
    'A3.3.2': [('SQL', '8-10')],
    'A3.3.3': [('SQL', '12-16')],
    'A3.3.4': [('SQL', '11')],
    'A3.3.5': [('VIEW', '2-5')],
    'A3.3.6': [('VIEW', '6-12')],
    'A3.4.1': [('ALT', '2-8')],
    'A3.4.2': [('ALT', '10-12')],
    'A3.4.3': [('ALT', '13-16')],
    'A3.4.4': [('DIST', '2-7')],
    'B1.1.1': [('CT', '3-8,10')],
    'B1.1.2': [('CT', '9')],
    'B1.1.3': [('CT', '9')],
    'B1.1.4': [('CT', '12-16')],
    'B2.1.1': [('PF', '3-9'), ('PC', '6')],
    'B2.1.2': [('PF', '10-11')],
    'B2.1.3': [('PF', '12-13'), ('FARM', '32-33')],
    'B2.1.4': [('PF', '14')],
    'B2.2.1': [('DS', '2-4')],
    'B2.2.2': [('DS', '3-5')],
    'B2.2.3': [('DS', '6-11')],
    'B2.2.4': [('DS', '12-14')],
    'B2.3.1': [('PC', '2')],
    'B2.3.2': [('PC', '3')],
    'B2.3.3': [('PC', '4')],
    'B2.3.4': [('PC', '5-7')],
    'B2.4.1': [('BIGO', '2-17')],
    'B2.4.2': [('SRCH', '2-9'), ('REC', '31-33')],
    'B2.4.3': [('SORT', '2-14')],
    'B2.4.4': [('REC', '1,3-19,27-30,34-36')],
    'B2.4.5': [('REC', '20-26,31-33,37')],
    'B2.5.1': [('FILE', '2-15')],
    'B3.1.1': [('OOP1', '3-8,32,36-37'), ('FARM', '2-4')],
    'B3.1.2': [('OOP1', '17-30')],
    'B3.1.3': [('OOP1', '10-12,16')],
    'B3.1.4': [('OOP1', '6-9,13-14,25-31'), ('FARM', '5-10,12,15-33,37')],
    'B3.1.5': [('OOP1', '15,33'), ('FARM', '8,11,13-14')],
    'B3.2.1': [('OOP2', '3-5'), ('OOP1', '24,34'), ('FARM', '34')],
    'B3.2.2': [('OOP2', '6-9'), ('OOP1', '35'), ('FARM', '35-36')],
    'B3.2.3': [('OOP2', '10-15')],
    'B3.2.4': [('OOP2', '16-21'), ('OOP1', '18-23')],
    'B3.2.5': [('DP', '2-11')],
    'B4.1.1': [('LL', '2-3')],
    'B4.1.2': [('LL', '4-17'), ('LLM', '2-10')],
    'B4.1.3': [('LL', '18-20'), ('LLC', '2-17'), ('LLM', '6-7')],
    'B4.1.4': [('BST', '2-20'), ('BSTC', '2-18')],
    'B4.1.5': [('SETS', '2-7')],
}

# quizzes, past papers, exercise files, videos... for a statement, subtopic or topic (a key ending in / = whole folder)
EXTRA = {
    'A1': ['A1REV'],
    'A1.1.1': ['CPUQ'], 'A1.1.5': ['CPUQ'],
    'A1.1.2': ['GPUQ'], 'A1.1.3': ['GPUQ'],
    'A1.3': ['A13QP', 'A13MS'],
    'A1.3.3': ['SCHED/'],
    'A3.4.3': ['DM/'],
    'B1.1': ['CTX'],
    'B1.1.4': ['FCX'],
    'B2': ['B2QP', 'B2MS'],
    'B2.1': ['PYX'],
    'B2.3': ['PYX', 'PCX'],
    'B2.5.1': ['FILEX/'],
    'B3': ['CARP', 'TREAS'],
    'B4': ['OD', 'ODMS', 'ODPY'],
    'B4.1.3': ['LLX', 'BIKE'],
}

ICON = {'slides': '▦', 'doc': '¶', 'pdf': '⎙', 'image': '◩', 'video': '▶', 'text': '≡'}
TYPE_LABEL = {'slides': 'Slides', 'doc': 'Document', 'pdf': 'PDF', 'image': 'Image', 'video': 'Video', 'text': 'Text file'}

# ---------------------------------------------------------------- reading the built slide pages
CODE = re.compile(r'^\s*(?:[▪•●\-–]\s*)?([AB])\.?\s?([1-4])\.(\d{1,2})\.(\d{1,2})\b\.?\s*(.*)$', re.S)
SUBCODE = re.compile(r'^\s*([AB]\.?\d\.\d{1,2}\.\d{1,2}_\d+([a-z]?))\s+(.*)$', re.S)
LIT_BULLET = re.compile(r'^\s*[•▪●◦○–\-]\s+')
P = re.compile(r'<div class="p (l\d)([^"]*)">(.*?)</div>(?=<div class="(?:p |gap|shape|content)|</div>|</h2>|</t[dh]>)', re.S)


def _clean(h):
    h = re.sub(r'<span class="b">.*?</span>', '', h, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', h))).strip()


def subpoint_html(t):
    m = SUBCODE.match(t)
    return f'<span class="subc">{esc(m.group(1))}</span> {esc(m.group(3))}' if m else esc(t)


def code_key(c):
    return [c[0]] + [int(x) for x in re.findall(r'\d+', c)]


def read_deck(path):
    """-> list of (slide number, title, [(level, is_bullet, text)]) for a built slide page"""
    s = open(path, encoding='utf-8').read()
    out = []
    for m in re.finditer(r'<section[^>]*id="s(\d+)"[^>]*>(.*?)</section>', s, re.S):
        body = re.sub(r'<a class="thumb".*', '', m.group(2), flags=re.S)
        body = re.sub(r'<details class="notes".*', '', body, flags=re.S)
        t = re.search(r'<h2 class="st">(.*?)</h2>', body, re.S)
        title = _clean(t.group(1)) if t else ''
        ps = []
        for lv, cls, inner in P.findall(body):
            txt = _clean(inner)
            if not txt:
                continue
            bu = 'bu' in cls
            if not bu and LIT_BULLET.match(txt) and not CODE.match(txt):
                txt, bu = LIT_BULLET.sub('', txt), True
            ps.append((int(lv[1:]), bu, txt))
        out.append((int(m.group(1)), title, ps))
    return out


def statements_in(slides):
    """syllabus statements on a deck's slides -> list of dicts"""
    found = []
    for n, title, ps in slides:
        starts = [i for i, p in enumerate(ps) if CODE.match(p[2]) and len(CODE.match(p[2]).group(5)) >= 8]
        for k, i in enumerate(starts):
            lv, bu, t = ps[i]
            m = CODE.match(t)
            code = '%s%s.%s.%s' % m.groups()[:4]
            text = m.group(5).strip()
            subs = []
            for lv2, bu2, t2 in ps[i + 1:(starts[k + 1] if k + 1 < len(starts) else len(ps))]:
                if re.fullmatch(r'\(HL only\)\.?', t2):
                    text += ' ' + t2
                    continue
                sc = SUBCODE.match(t2)
                if sc:  # "A2.1.1_1 ..." sub-point (its own code), "_1a" one level down
                    subs.append((1 if sc.group(2) else 0, t2))
                    continue
                if (bu and lv2 <= lv) or (not bu and not bu2 and lv2 <= lv):
                    break
                subs.append((max(0, lv2 - lv - (1 if bu else 0)), t2))
            if subs and not any(SUBCODE.match(t2) for _, t2 in subs):
                top = min(d for d, _ in subs)
                subs = [(d - top, t2) for d, t2 in subs]
            found.append(dict(code=code, text=text, subs=subs, slide=n, title=title,
                              syllabus_slide=len(starts) > 1 or 'syllabus' in title.lower() or n <= 2))
    return found


def parse_ranges(spec, count):
    if spec == '*':
        return [(1, count)]
    out = []
    for part in spec.split(','):
        a, _, b = part.strip().partition('-')
        a, b = int(a), int(b or a)
        out.append((max(1, a), min(count, b)))
    return [r for r in out if r[0] <= r[1]]


# ---------------------------------------------------------------- page
def build(items, page, search_files=None, search_entries=None):
    by_rel = {it['rel']: it for it in items}
    pdir = os.path.join(OUT, 'p')

    def item_for(alias):
        rel = 'cs/' + F[alias]
        return by_rel.get(rel)

    def items_in(alias):
        pre = 'cs/' + F[alias]
        return sorted((it for it in items if it['rel'].startswith(pre)), key=lambda it: it['title'].lower())

    # read every CS slide page once
    decks = {}
    for it in items:
        if it['subject'] == 'cs' and it['type'] == 'slides':
            path = os.path.join(pdir, it['id'] + '.html')
            if os.path.exists(path):
                decks[it['rel']] = (it, read_deck(path))

    # statement wording: prefer teacher decks, a deck named for that subtopic, the "Syllabus Content" slide, most detail
    cands = defaultdict(list)
    for rel, (it, slides) in decks.items():
        student = bool(re.search(r'student|presentation', rel, re.I))
        for st in statements_in(slides):
            own = st['code'].rsplit('.', 1)[0] in it['title'].replace('_', '.')
            st['hl'] = '(HL only)' in st['text'] or 'HL' in st['title'] or bool(re.search(r'\bHL\b', it['title']))
            st['rank'] = (student, not own, not st['syllabus_slide'], -len(st['subs']), -sum(len(x[1]) for x in st['subs']), st['slide'])
            st['it'] = it
            cands[st['code']].append(st)
    stmts = {c: min(v, key=lambda s: s['rank']) for c, v in cands.items()}
    for c, v in cands.items():  # HL if any copy says so
        stmts[c]['hl'] = any(s['hl'] for s in v)

    def slide_titles(slides, ranges):
        cnt = defaultdict(int)
        for _, t, _ in slides:
            cnt[t.lower()] += 1
        seen, out = set(), []
        for n, t, ps in slides:
            if not t and len(ps) > 1 and re.fullmatch(r'[AB]\d(\.\d+)*', ps[0][2]) and len(ps[1][2]) <= 80:
                t = ps[1][2]  # untitled slide that starts with a topic tag ("A2.1"): use the line after it
            if not t or not any(a <= n <= b for a, b in ranges):
                continue
            k = t.lower()
            if cnt[k] > max(2, len(slides) * 0.25) or 'syllabus' in k or k in seen:
                continue
            seen.add(k)
            out.append(t if len(t) <= 60 else t[:57].rstrip(' ,;:-') + '…')
        return out

    def ref_slides(alias, spec):
        it = item_for(alias)
        if not it or it['rel'] not in decks:
            print('  syllabus: missing deck', alias)
            return ''
        slides = decks[it['rel']][1]
        ranges = parse_ranges(spec, len(slides))
        href = f'{it["id"].split("/", 1)[1]}.html'
        if spec == '*':
            rng = f'<a href="{href}#s1">all {len(slides)} slides</a>'
        else:
            rng = ', '.join(f'<a href="{href}#s{a}">{a}–{b}</a>' if a != b else f'<a href="{href}#s{a}">{a}</a>' for a, b in ranges)
            rng = ('slides ' if len(ranges) > 1 or ranges[0][0] != ranges[0][1] else 'slide ') + rng
        titles = slide_titles(slides, ranges)
        if len(titles) > 9:
            titles = titles[:9] + ['…']
        student = re.search(r'student|presentation', it['rel'], re.I)
        tag = '<span class="stag">student presentation</span>' if student else ''
        return (f'<div class="ref"><div class="rhead"><a class="rdeck" href="{href}#s{ranges[0][0]}"><span class="ic t-slides">▦</span>'
                f'{esc(it["title"])}</a>{tag}<span class="rng">{rng}</span></div>'
                + (f'<div class="stl">{" · ".join(esc(t) for t in titles)}</div>' if titles else '') + '</div>')

    def ref_extra(keys):
        links = []
        for alias in keys:
            for it in (items_in(alias) if alias.endswith('/') else [item_for(alias)]):
                if not it:
                    print('  syllabus: missing file', alias)
                    continue
                links.append(f'<a href="{it["id"].split("/", 1)[1]}.html"><span class="ic t-{it["type"]}">{ICON[it["type"]]}</span>{esc(it["title"])}</a>')
        if not links:
            return ''
        return f'<div class="xref"><span class="xl">Practice &amp; extra</span>{"".join(links)}</div>'

    def qlink(c):
        n = qcount.get(c)
        return (f'<div class="xref"><span class="xl">Practice</span><a href="questions.html#{c}"><span class="ic">?</span>'
                f'{n} exam question{"s" if n != 1 else ""} with answers</a></div>') if n else ''

    known_sub = {s for _, _, subs in TOPICS for s, _ in subs}
    topics = [list(t) for t in TOPICS]
    other = sorted({c.rsplit('.', 1)[0] for c in stmts} - known_sub, key=code_key)
    for sub in other:  # statements from decks added later
        top = next((t for t in topics if t[0] == sub.split('.')[0]), None)
        if top is None:
            top = [sub.split('.')[0], '', []]
            topics.append(top)
        top[2] = sorted(list(top[2]) + [(sub, '')], key=lambda x: code_key(x[0]))

    try:
        import questions
        qcount = questions.counts()
    except Exception:
        qcount = {}
    toc, body, entries = [], [], []
    n_total = n_hl = 0
    for tcode, tname, subs in topics:
        sub_html = []
        for scode, sname in subs:
            codes = sorted((c for c in stmts if c.rsplit('.', 1)[0] == scode), key=code_key)
            if not codes:
                continue
            arts = []
            for c in codes:
                st = stmts[c]
                n_total += 1
                n_hl += st['hl']
                text = re.sub(r'\s*\(HL only\)\.?\s*$', '', st['text'])
                subs_html = ''
                if st['subs']:
                    subs_html = '<ul class="subs">' + ''.join(f'<li class="d{min(d, 3)}">{subpoint_html(t)}</li>' for d, t in st['subs']) + '</ul>'
                refs = ''.join(ref_slides(a, r) for a, r in SLIDES.get(c, []))
                if not refs:
                    refs = '<div class="ref none">No slides linked yet.</div>'
                src = st['it']
                where = (f'<a class="from" href="{src["id"].split("/", 1)[1]}.html#s{st["slide"]}" title="Where this statement is on the slides">'
                         f'from {esc(src["title"])}, slide {st["slide"]}</a>')
                hl = '<span class="hlb">HL only</span>' if st['hl'] else ''
                arts.append(f'<article class="stmt{" hl" if st["hl"] else ""}" id="{c}"><a class="code" href="#{c}">{c}</a>'
                            f'<div class="stm"><p class="stext">{esc(text)}{hl}</p>{subs_html}'
                            f'<div class="refs">{refs}{ref_extra(EXTRA.get(c, []))}{qlink(c)}</div>{where}</div></article>')
                entries.append([c, text, '\n'.join(t for _, t in st['subs'])])
            nums = sorted(int(c.rsplit('.', 1)[1]) for c in codes)
            gaps = [f'{scode}.{k}' for k in range(1, nums[-1]) if k not in nums]
            gap = (f'<p class="gapnote">{", ".join(gaps)} {"is" if len(gaps) == 1 else "are"} not on any slide in these notes.</p>'
                   if gaps else '')
            label = f'{scode} {sname}'.strip()
            toc.append(f'<li><a href="#{scode}"><span class="n">{scode}</span><span class="l">{esc(sname)}</span></a></li>')
            sub_html.append(f'<section class="subtopic" id="{scode}"><h3>{esc(label)}</h3>{ref_extra(EXTRA.get(scode, []))}'
                            f'{"".join(arts)}{gap}</section>')
        if sub_html:
            toc.insert(len(toc) - len(sub_html), f'<li class="tt"><a href="#{tcode}"><span class="l">{tcode} {esc(tname)}</span></a></li>')
            body.append(f'<section class="topic" id="{tcode}"><h2>{tcode} {esc(tname)}</h2>{ref_extra(EXTRA.get(tcode, []))}{"".join(sub_html)}</section>')

    root = '../../'
    head = (f'<div class="dochead"><div class="kicker">Computer Science</div><h1>Syllabus statements</h1>'
            f'<div class="meta">{n_total} statements from the “Syllabus Content” slides, word for word · '
            f'each one links to the slides that explain it</div></div>'
            '<div class="sylbar"><input type="search" class="sylfilter" placeholder="Filter statements…" aria-label="Filter statements">'
            f'<label class="hltog"><input type="checkbox"> Hide HL only ({n_hl})</label><span class="sylcount"></span></div>')
    toc_html = f'<aside class="toc syltoc"><ol>{"".join(toc)}</ol></aside>'
    main = f'<div class="layout has-toc">{toc_html}<main class="main syl">{head}{"".join(body)}<p class="sylnone" hidden>No statements match.</p></main></div>'
    crumbs = [f'<a href="{root}../index.html">Home</a>', f'<a href="{root}../index.html#cs">Computer Science</a>', '<b>Syllabus statements</b>']
    out = page('CS syllabus statements', root, main, crumbs, body_cls='sylpage s-cs').replace('{TOOLS}', '')
    with open(os.path.join(pdir, 'cs', 'syllabus.html'), 'w') as f:
        f.write(out)
    if search_files is not None:
        fi = len(search_files)
        search_files.append(['cs/syllabus', 'CS syllabus statements', 'cs', '', 'syllabus'])
        for c, text, subs in entries:
            search_entries.append([fi, c, text, subs])
    missing = sorted(set(SLIDES) - set(stmts), key=code_key)
    if missing:
        print('  syllabus: mapped but not found on slides:', missing)
    print(f'  syllabus: {n_total} statements, {sum(1 for c in stmts if c in SLIDES)} linked')
    return n_total


if __name__ == '__main__':
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build as B
    its = []
    for rel in B.discover():
        typ = B.TYPE_OF.get(os.path.splitext(rel)[1].lower())
        if typ:
            its.append(dict(rel=rel, id=file_id(rel), type=typ, subject=rel.split('/')[0],
                            title=os.path.splitext(os.path.basename(rel))[0]))
    build(its, B.page)
