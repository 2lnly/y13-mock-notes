"""Spoken versions of the CS question bank: each question read out, then (after thinking time in the player)
a chime, the answer and why it is the answer.  Uses the same offline voice model as podcast.py (Kokoro).

    python qaudio.py              render clips that are new or changed
    python qaudio.py --force      render them all again
    python qaudio.py A2.1 B4      only these subtopics / statements
    python qaudio.py --say "text" render one test clip to <out>/test.mp3

Scripts:  _build/audio/<subtopic>.json   [{k, skip, skip_reason?, q, pts, why}]   (k = the question's data-k)
Output:   <school>/cs-audio/<k>-q.mp3 (question), <k>-a.mp3 (answer), silence-<n>.mp3, index.json
          Not published with the site (too big for GitHub Pages); see README.txt.
Spoken-text rules (for whoever writes the scripts): plain sentences, no markdown or symbols; capitals are spelled
letter by letter unless listed in SAY below; {A} spells a single letter or a short code (variables, inputs, nodes).
Needs: python3, ffmpeg.
"""
import os, re, sys, json, glob, time, hashlib, subprocess
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
_TTS = os.path.join(HERE, 'cache', 'tts')
_PY = next((p for p in (os.path.join(_TTS, 'gpuvenv', 'bin', 'python'), os.path.join(_TTS, 'venv', 'bin', 'python'))
            if os.path.exists(p)), None)
# run inside the voice model's environment (podcast.py sets it up the first time)
if __name__ == '__main__' and (not _PY or os.path.realpath(sys.prefix) != os.path.realpath(os.path.dirname(os.path.dirname(_PY)))):
    if not _PY:
        subprocess.check_call([sys.executable, os.path.join(HERE, 'podcast.py'), '--setup-only'])
        _PY = os.path.join(_TTS, 'venv', 'bin', 'python')
    os.execv(_PY, [_PY] + sys.argv)
import podcast as P  # noqa: E402  (voice model, letter names, text clean-up)

import numpy as np  # noqa: E402

SCHOOL = os.path.dirname(os.path.dirname(HERE))
SDIR = os.path.join(HERE, 'audio')
OUT = os.path.join(SCHOOL, 'cs-audio')
VOICE_Q, VOICE_A = 'am_michael', 'af_heart'
SPEED = 1.0
SR = 24000
BITRATE = '32k'
SILENCES = (15, 30, 45, 60, 90, 120)
RENDER_VERSION = 1  # bump to re-render everything after changing how clips are made

# how to say things the voice model gets wrong. Value: '/ipa/' or a respelling to read as text.
SAY = {
    # capitals said as a word
    'RAM': 'ram', 'ROM': 'rom', 'NIC': 'nick', 'LAN': 'lan', 'WAN': 'wan', 'PAN': 'pan', 'NAT': 'nat', 'MAC': 'mac',
    'PIN': 'pin', 'CAD': 'cad', 'CAM': 'cam', 'RAID': 'raid', 'ACID': 'acid', 'CRUD': 'crud', 'UNIX': 'unix',
    'LINUX': 'linux', 'NAND': 'nand', 'NOR': 'nor', 'AND': 'and', 'OR': 'or', 'NOT': 'not', 'TRUE': 'true',
    'FALSE': 'false', 'NULL': 'null', 'CAPTCHA': 'captcha', 'BASIC': 'basic', 'COBOL': 'cobol', 'WIFI': 'wifi',
    'ASCII': '/ˈæski/', 'GUI': '/ɡˈuːi/', 'JSON': '/dʒˈeɪsən/', 'BIOS': '/bˈaɪɑːs/', 'IMAP': '/ˈaɪmæp/',
    'LIFO': '/lˈaɪfoʊ/', 'FIFO': '/fˈaɪfoʊ/', 'CISC': '/sˈɪsk/', 'RISC': '/ɹˈɪsk/', 'SIMD': '/sˈɪmdiː/',
    'MIMD': '/mˈɪmdiː/', 'SATA': '/sˈɑːtə/', 'NAS': '/nˈæs/', 'OLAP': '/ˈoʊlæp/', 'XOR': '/ˈɛksɔːɹ/',
    'xor': '/ˈɛksɔːɹ/', 'XNOR': '/ˈɛksnɔːɹ/', 'xnor': '/ˈɛksnɔːɹ/', 'DRAM': '/dˈiːɹæm/', 'SRAM': '/ˈɛsɹæm/',
    'VRAM': '/vˈiːɹæm/', 'SDRAM': '/ˌɛsdˈiːɹæm/', 'VLAN': '/vˈiːlæn/', 'WLAN': '/dˌʌbəljuːlˈæn/',
    # mixed case
    'SaaS': '/sˈæs/', 'PaaS': '/pˈæs/', 'IaaS': '/ˈaɪæs/', 'DoS': '/dˈɑːs/', 'DDoS': '/dˈiːdɑːs/', 'VoIP': '/vˈɔɪp/',
    'IoT': '/ˌaɪ ˌoʊ tˈiː/', 'IPv4': '/ˌaɪ pˌiː vˌiː fˈɔːɹ/', 'IPv6': '/ˌaɪ pˌiː vˌiː sˈɪks/', 'MySQL': '/mˌaɪ ˌɛs kjˌuː ˈɛl/',
    'NoSQL': '/nˌoʊ ˌɛs kjˌuː ˈɛl/', 'SQLite': '/ˌɛs kjˌuː ˌɛl ˈaɪt/', 'Wi-Fi': 'wifi', 'PCIe': '/pˌiː sˌiː ˌaɪ ˈiː/',
    'GHz': 'gigahertz', 'MHz': 'megahertz', 'KB': 'kilobytes', 'MB': 'megabytes', 'GB': 'gigabytes',
    'TB': 'terabytes', 'PB': 'petabytes', 'Kbps': 'kilobits per second', 'Mbps': 'megabits per second',
    'Gbps': 'gigabits per second', 'KiB': 'kibibytes', 'MiB': 'mebibytes', 'GiB': 'gibibytes',
    'JPEG': '/dʒˈeɪpɛɡ/', 'MPEG': '/ˈɛmpɛɡ/', 'GIF': '/ɡˈɪf/', 'GIFs': '/ɡˈɪfs/', 'ZIP': 'zip', 'FLAC': '/flˈæk/',
    'CUDA': '/kˈuːdə/', 'ASIC': '/ˈeɪsɪk/', 'ASICs': '/ˈeɪsɪks/', 'eMMC': '/ˌiː ˌɛm ˌɛm sˈiː/', 'eMMCs': '/ˌiː ˌɛm ˌɛm sˈiːz/',
    'kHz': 'kilohertz', 'microSD': '/mˌaɪkɹoʊ ˌɛs dˈiː/', 'InnoDB': '/ˌɪnoʊ diː bˈiː/', 'PostgreSQL': '/pˈoʊstɡɹɛs kjˌuː ˈɛl/',
    'OpenCL': '/ˌoʊpən siː ˈɛl/', 'OmniCorp': 'omni corp', 'BrightCo': 'bright co', 'SitWell': 'sit well',
    'SYN': '/sˈɪn/', 'ACK': '/ˈæk/', 'FIN': '/fˈɪn/', 'CIDR': '/sˈaɪdɚ/', 'P2P': '/pˌiː tə pˈiː/', 'WWW': '/dˌʌbəljuː dˌʌbəljuː dˈʌbəljuː/',
    'asc': 'ascending', 'desc': 'descending', 'avg': 'average', 'ilike': 'I like',
    'OK': 'okay', 'RADIUS': 'radius', 'DORA': 'dora', 'POP': 'pop', 'CAP': 'cap', 'DBSCAN': '/dˌiː bˈiː skæn/',
    'BSON': '/bˈiːsən/', 'NVRAM': '/ˌɛn vˈiːɹæm/', 'MongoDB': '/mˈɑːŋɡoʊ diː bˈiː/', 'DynamoDB': '/dˈaɪnəmoʊ diː bˈiː/',
    'iOS': '/ˌaɪ ˌoʊ ˈɛs/', 'JavaScript': 'java script',
    'atomicity': '/ˌætəmˈɪsɪɾi/', 'Atomicity': '/ˌætəmˈɪsɪɾi/', 'atomic': '/ətˈɑːmɪk/',
    'denary': '/dˈiːnəɹi/', 'Python': '/pˈaɪθɑːn/', 'enqueue': '/ɛnkjˈuː/', 'dequeue': '/diːkjˈuː/',
    'enqueued': '/ɛnkjˈuːd/', 'dequeued': '/diːkjˈuːd/', 'enqueues': '/ɛnkjˈuːz/', 'dequeues': '/diːkjˈuːz/',
    'boolean': '/bˈuːliən/', 'Boolean': '/bˈuːliən/', 'cache': '/kˈæʃ/', 'caches': '/kˈæʃɪz/', 'cached': '/kˈæʃt/',
    'char': '/tʃˈɑːɹ/', 'varchar': '/vˈɑːɹtʃɑːɹ/', 'VARCHAR': '/vˈɑːɹtʃɑːɹ/', 'str': '/stɹˈɪŋ/',
    'int': '/ˈɪnt/', 'init': '/ɪnˈɪt/', 'bool': '/bˈuːl/', 'pseudocode': '/sˈuːdoʊkoʊd/',
}
WORDS_RE = '|'.join(re.escape(w) for w in sorted(SAY, key=len, reverse=True))
TOKEN = re.compile(r"\{(?P<let>[A-Za-z0-9]{1,4})\}"
                   r"|(?<![\w'’-])(?:(?P<say>" + WORDS_RE + r")"
                   r"|(?P<acr>[A-Z]{2,7})(?P<pl>s|'s|’s)?(?P<num>\d{1,2})?"
                   r"|(?P<ld>[A-Z])(?P<ldn>\d{1,3})(?P<lds>[a-z]?)"      # L1, L2, L1i, S3, H264
                   r"|(?P<one>[B-HJ-Z]))(?![\w'’-])")
DIGIT = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine']


def pre(t):
    for a, b in ((r'\b[Rr]ead[- ]only\b', 'reed only'), (r'\b[Rr]ead-write\b', 'reed write'), (r'\bTCP/IP\b', 'TCP IP'), (r'\bI/O\b', 'I O'), (r'\bA/B\b', 'A or B'), (r'\bn/a\b', 'not applicable'),
                 (r'\bvs\b', 'versus'), (r'\b802\b', 'eight oh two'), (r'[‘’]', "'"), (r'–|—', ', '), (r'\s+', ' ')):
        t = re.sub(a, b, t)
    return t.strip()


def phon(tok, text):
    text = P.clean(pre(text))
    parts, last = [], 0
    for m in TOKEN.finditer(text):
        parts.append(('t', text[last:m.start()]))
        last = m.end()
        if m.group('let'):
            s = m.group('let')
            ipa = ' '.join(P.stress(P.LETTER[c.upper()], 'ˈ') if c.isalpha() else tok.phonemize(DIGIT[int(c)], 'en-us').strip()
                           for c in s)
            parts.append(('p', ipa))
        elif m.group('say'):
            v = SAY[m.group('say')]
            parts.append(('p', v.strip('/')) if v.startswith('/') else ('t', v))
        elif m.group('ld'):
            num = tok.phonemize(m.group('ldn'), 'en-us').strip()
            ipa = P.stress(P.LETTER[m.group('ld')], 'ˌ') + ' ' + num
            if m.group('lds'):
                ipa += ' ' + P.stress(P.LETTER[m.group('lds').upper()], 'ˈ')
            parts.append(('p', ipa))
        elif m.group('one'):
            parts.append(('p', P.stress(P.LETTER[m.group('one')], 'ˈ')))
        else:
            acr = m.group('acr')
            v = SAY.get(acr)
            if v and not v.startswith('/'):
                parts.append(('t', v + (m.group('pl') and 's' or '')))
                ipa = None
            else:
                ipa = v.strip('/') if v else P.spell(acr)
                if m.group('pl'):
                    ipa += 'z'
            if m.group('num'):
                n = int(m.group('num'))
                num = tok.phonemize(P.NUM[n] if n < len(P.NUM) else str(n), 'en-us').strip()
                if ipa is None:
                    parts.append(('p', num))
                else:
                    ipa += ' ' + num
            if ipa is not None:
                parts.append(('p', ipa))
    parts.append(('t', text[last:]))
    out = []
    for kind, s in parts:
        if kind == 't':
            s = s.strip()
            if not s:
                continue
            if not re.search(r'\w', s):  # bare punctuation between two special tokens: keep it as a pause
                out.append(s)
                continue
            s = tok.phonemize(s, 'en-us').strip()
        out.append(s)
    return re.sub(r'\s+([,.!?;:…])', r'\1', ' '.join(out))


def chime():
    t = np.arange(int(SR * 0.16)) / SR
    tone = lambda f, d: (np.sin(2 * np.pi * f * t) * 0.6 + np.sin(4 * np.pi * f * t) * 0.15) * np.exp(-t * d)
    a = np.concatenate([tone(659.25, 18), tone(880.0, 9), np.zeros(int(SR * 0.05))]) * 0.32
    return a.astype(np.float32)


def silence(sec):
    return np.zeros(int(SR * sec), dtype=np.float32)


def speak(k, text, voice):
    ph = phon(k.tokenizer, text)
    if not ph:
        return silence(0)
    a, sr = k.create(ph, voice=voice, speed=SPEED, is_phonemes=True)
    assert sr == SR
    return a.astype(np.float32)


def speak_ph(k, ph, voice):
    if not ph:
        return silence(0)
    a, sr = k.create(ph, voice=voice, speed=SPEED, is_phonemes=True)
    assert sr == SR
    return a.astype(np.float32)


def marks_phrase(m):
    return f'For {m} mark{"" if m == 1 else "s"}.'


def encode(audio, path, title=''):
    peak = float(np.max(np.abs(audio))) or 1.0
    pcm = (audio * min(1.0, 0.95 / peak) * 32767).astype('<i2')
    tmp = path + '.part.mp3'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', str(SR), '-ac', '1', '-i', '-',
                    '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', str(SR), '-c:a', 'libmp3lame', '-b:a', BITRATE, '-ac', '1',
                    '-metadata', f'title={title}', '-metadata', 'album=CS exam question bank', tmp],
                   input=pcm.tobytes(), check=True)
    os.replace(tmp, path)


def load_scripts(only=()):
    """{k: entry} with the question's marks and id added from the question bank"""
    import questions as Q
    stmts, qs = Q.load()
    info = {}
    seen = {}
    for q in qs:
        seen[q['statement']] = seen.get(q['statement'], 0) + 1
        k = hashlib.md5((q['statement'] + '|' + q['question']).encode()).hexdigest()[:10]
        info[k] = dict(marks=q['marks'], id=f"{q['statement']}-q{seen[q['statement']]}", statement=q['statement'])
    out = {}
    for p in sorted(glob.glob(os.path.join(SDIR, '*.json'))):
        for e in json.load(open(p, encoding='utf-8')):
            if e['k'] not in info:
                print('  unknown question key', e['k'], 'in', os.path.basename(p))
                continue
            e.update(info[e['k']])
            if only and not any(e['statement'].startswith(o) for o in only):
                continue
            out[e['k']] = e
    return out


def digest(*parts):
    return hashlib.md5(json.dumps([RENDER_VERSION, VOICE_Q, VOICE_A, SPEED, BITRATE] + list(parts)).encode()).hexdigest()[:12]


def main():
    force = '--force' in sys.argv
    say = next((sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == '--say'), None)
    only = [a for a in sys.argv[1:] if not a.startswith('--') and a != say]
    os.makedirs(OUT, exist_ok=True)
    k = P.load_model()
    if say is not None:
        encode(np.concatenate([silence(0.3), speak(k, say, VOICE_A), silence(0.4)]), os.path.join(OUT, 'test.mp3'))
        print(phon(k.tokenizer, say))
        print(os.path.join(OUT, 'test.mp3'))
        return
    for s in SILENCES:
        p = os.path.join(OUT, f'silence-{s}.mp3')
        if not os.path.exists(p):
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'anullsrc=r={SR}:cl=mono', '-t', str(s),
                            '-c:a', 'libmp3lame', '-b:a', '8k', p], check=True)
    idx_path = os.path.join(OUT, 'index.json')
    try:
        index = json.load(open(idx_path))
    except Exception:
        index = {}
    scripts = load_scripts(only)
    todo = [e for e in scripts.values() if not e.get('skip')]
    ding = chime()
    pool = ThreadPoolExecutor(max_workers=max(2, (os.cpu_count() or 4) - 2))
    futs, t0, done = [], time.time(), 0
    for e in todo:
        ph = [phon(k.tokenizer, e['q'] + ' ' + marks_phrase(e['marks'])), phon(k.tokenizer, 'Answer. ' + e['pts']), phon(k.tokenizer, e['why'])]
        d = digest(*ph)
        qp, ap = os.path.join(OUT, e['k'] + '-q.mp3'), os.path.join(OUT, e['k'] + '-a.mp3')
        if not force and index.get(e['k'], {}).get('d') == d and os.path.exists(qp) and os.path.exists(ap):
            continue
        qa = np.concatenate([silence(0.25), speak_ph(k, ph[0], VOICE_Q), silence(0.35)])
        aa = np.concatenate([silence(0.1), ding, silence(0.3), speak_ph(k, ph[1], VOICE_A), silence(0.55),
                             speak_ph(k, ph[2], VOICE_A), silence(0.6)])
        futs.append(pool.submit(encode, qa, qp, e['id'] + ' question'))
        futs.append(pool.submit(encode, aa, ap, e['id'] + ' answer'))
        index[e['k']] = {'d': d, 'q': round(len(qa) / SR, 1), 'a': round(len(aa) / SR, 1)}
        done += 1
        if done % 50 == 0:
            el = time.time() - t0
            print(f'  {done}/{len(todo)} rendered  ({el:.0f}s, about {el / done * (len(todo) - done) / 60:.0f} min left)', flush=True)
            json.dump(index, open(idx_path, 'w'))
    for f in futs:
        f.result()
    pool.shutdown()
    live = {e['k'] for e in load_scripts() .values() if not e.get('skip')}
    index = {kk: v for kk, v in index.items() if kk in live or only}
    json.dump(index, open(idx_path, 'w'))
    tot = sum(v['q'] + v['a'] for v in index.values())
    print(f'done: {done} rendered now, {len(index)} questions with audio, {tot / 3600:.1f} h of speech, '
          f'{sum(os.path.getsize(os.path.join(OUT, f)) for f in os.listdir(OUT) if f.endswith(".mp3")) / 1e6:.0f} MB')


if __name__ == '__main__':
    main()
