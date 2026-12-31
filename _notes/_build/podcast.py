"""Turn two-host podcast scripts into MP3s with a local voice model (Kokoro, runs offline).

    python podcast.py                 render every script that is new or changed
    python podcast.py --force         render them all again
    python podcast.py "Ch04 Ep1"      render only scripts whose name contains this
    python podcast.py --url=https://…/   also write feed.xml (a podcast feed) for the MP3s hosted at that address

Scripts: <school>/notebooklm/<subject>/podcast scripts/*.md     MP3s: <school>/notebooklm/<subject>/podcasts/
It also writes podcasts/index.html: a page with a player and the transcript for each episode.
Script format: a "# Title" line, then one line per turn, each starting with "A:" or "B:" (the two hosts).
Write acronyms in capitals (AD, SRAS, GDP) and labels as on the slides (P1, Qe, AD2): they are spelled out
when spoken. The first run sets up its own Python environment and downloads the voice model (~350 MB).
Needs: python3, ffmpeg.
"""
import os, re, sys, glob, subprocess, json, time

HERE = os.path.dirname(os.path.abspath(__file__))
TTS = os.path.join(HERE, 'cache', 'tts')
PY = os.path.join(TTS, 'venv', 'bin', 'python')
GPU_PY = os.path.join(TTS, 'gpuvenv', 'bin', 'python')  # optional: same packages with onnxruntime-gpu, ~80x faster
if os.path.exists(GPU_PY):
    PY = GPU_PY
MODEL = os.path.join(TTS, 'kokoro-v1.0.onnx')
VOICES = os.path.join(TTS, 'voices-v1.0.bin')
URL = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'


def setup():
    os.makedirs(TTS, exist_ok=True)
    if not os.path.exists(PY):
        print('Setting up the voice model environment (one time)...')
        subprocess.check_call([sys.executable, '-m', 'venv', os.path.join(TTS, 'venv')])
        subprocess.check_call([PY, '-m', 'pip', 'install', '-q', 'kokoro-onnx', 'soundfile'])
    for f in (MODEL, VOICES):
        if not os.path.exists(f):
            import urllib.request
            print('Downloading', os.path.basename(f), '...')
            urllib.request.urlretrieve(URL + os.path.basename(f), f + '.part')
            os.replace(f + '.part', f)


# a venv's python is a symlink to the system one, so compare environments, not executables
if __name__ == '__main__' and os.path.realpath(sys.prefix) != os.path.realpath(os.path.dirname(os.path.dirname(PY))):
    setup()
    os.execv(PY, [PY] + sys.argv)

import numpy as np
from kokoro_onnx import Kokoro

SCHOOL = os.path.dirname(os.path.dirname(HERE))
SUBJECTS = ['econ']
VOICE = {'A': 'af_heart', 'B': 'am_michael'}
SPEED = 1.05
TURN_GAP = 0.32  # seconds of silence between speakers
ALBUM = {'econ': 'Y13 Econ revision podcasts'}

# ------------------------------------------------------------------ pronunciation
LETTER = {'A': 'eɪ', 'B': 'biː', 'C': 'siː', 'D': 'diː', 'E': 'iː', 'F': 'ɛf', 'G': 'dʒiː', 'H': 'eɪtʃ', 'I': 'aɪ',
          'J': 'dʒeɪ', 'K': 'keɪ', 'L': 'ɛl', 'M': 'ɛm', 'N': 'ɛn', 'O': 'oʊ', 'P': 'piː', 'Q': 'kjuː', 'R': 'ɑːɹ',
          'S': 'ɛs', 'T': 'tiː', 'U': 'juː', 'V': 'viː', 'W': 'dʌbəljuː', 'X': 'ɛks', 'Y': 'waɪ', 'Z': 'ziː'}
# capitals said as a word, not letter by letter (anything else in capitals is spelled out)
AS_WORD = {'OPEC', 'NASA', 'NATO', 'ASEAN', 'COVID', 'OK', 'UNESCO', 'UNICEF', 'FIFA', 'BRICS', 'MERCOSUR', 'NAFTA',
           'SARS', 'AIDS', 'COP', 'FOMO', 'SWOT', 'TASK', 'CAP', 'CELL'}
WORDS = {'NAIRU': 'nˈaɪɹuː', 'Keynesian': 'kˈeɪnziən', 'Keynesians': 'kˈeɪnziənz', 'Keynes': 'kˈeɪnz',
         "Keynes's": 'kˈeɪnzɪz', 'Pigouvian': 'pɪɡˈuːviən', 'Abenomics': 'ˌɑːbənˈɑːmɪks'}
SUBSCRIPT = {'e': 'iː', 'd': 'diː', 's': 'ɛs', 'm': 'ɛm', 'f': 'ɛf', 'p': 'piː', 'c': 'siː', 'w': 'dʌbəljuː'}
TOKEN = re.compile(r"(?<![\w'’-])(?:"
                   r"(?P<acr>[A-Z]{2,6})(?P<pl>s|'s|’s)?(?P<num>\d{1,2})?"     # AD, SRAS1, MNCs, AD's
                   r"|(?P<lab>[PQY])(?P<sub>[edsmfpcw]|max|min|opt)"           # Pe, Qd, Yp, Pmax, Qopt
                   r"|(?P<word>" + '|'.join(map(re.escape, WORDS)) + r")"
                   r")(?![\w'’-])")
NUM = ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'eleven', 'twelve']


VOWEL = re.compile('[aeiouɑɐɒæəɚɛɜɪʊʌɔ]')


def stress(ipa, mark):
    """put the stress mark just before the first vowel, the way the voice model was trained ("dʒˈiː")"""
    m = VOWEL.search(ipa)
    return ipa[:m.start()] + mark + ipa[m.start():] if m else mark + ipa


def spell(letters):
    out = ''
    for i, c in enumerate(letters):
        ipa = LETTER[c]
        if out and not VOWEL.match(out[-1]) and out[-1] != 'ː' and VOWEL.match(ipa):
            out += ' '  # "H L": keep "aitch" and "el" apart so they don't run together
        out += stress(ipa, 'ˈ' if i == len(letters) - 1 else 'ˌ')
    return out


def clean(t):
    """text fixes before phonemes: money, ranges, abbreviations, symbols"""
    unit = {'$': 'dollar', '£': 'pound', '€': 'euro', '¥': 'yen'}
    scale = {'m': 'million', 'bn': 'billion', 'b': 'billion', 'k': 'thousand', 'tn': 'trillion', 'trn': 'trillion'}

    def money(m):
        n, sc = m.group(2), (m.group(3) or '')
        sc = scale.get(sc.lower(), sc)
        u = unit[m.group(1)]
        if u != 'yen' and not (n == '1' and not sc):
            u += 's'
        return ' '.join(x for x in (n, sc, u) if x)
    t = re.sub(r'([$£€¥])\s?(\d[\d,]*(?:\.\d+)?)(?:\s?(million|billion|trillion|bn|tn|trn|m|b|k)\b)?', money, t)
    t = re.sub(r'\b((?:19|20)\d\d)\s?[–—-]\s?((?:19|20)\d\d)\b', r'\1 to \2', t)
    t = re.sub(r'\b(19|20)(\d\d)\s?[–—-]\s?(\d\d)\b', r'\1\2 to \1\3', t)
    t = re.sub(r'(\d)\s?[–—]\s?(\d)', r'\1 to \2', t)
    for a, b in ((r'\be\.g\.,?', 'for example,'), (r'\bi\.e\.,?', 'that is,'), (r'\betc\.', 'et cetera.'),
                 (r'\bvs\.?(?=\s)', 'versus'), (r'\bapprox\.', 'approximately'), (r'&', ' and '),
                 (r'(?<=\w)/(?=\w)', ' or '), (r'\*+', ''), (r'[“”]', '"'), (r'\s+', ' ')):
        t = re.sub(a, b, t)
    return t.strip()


def to_phonemes(tok, text):
    text = clean(text)
    parts, last = [], 0
    for m in TOKEN.finditer(text):
        if m.group('acr') and m.group('acr') in AS_WORD:
            continue
        parts.append(('t', text[last:m.start()]))
        if m.group('word'):
            ipa = WORDS[m.group('word')]
        elif m.group('lab'):
            sub = m.group('sub')
            ipa = stress(LETTER[m.group('lab')], 'ˌ') + ' ' + (
                stress(SUBSCRIPT[sub], 'ˈ') if sub in SUBSCRIPT else tok.phonemize(sub, 'en-us').strip())
        else:
            acr = m.group('acr')
            ipa = WORDS.get(acr) or spell(acr)
            if m.group('pl'):
                ipa += 'z'
            if m.group('num'):
                n = int(m.group('num'))
                ipa += ' ' + tok.phonemize(NUM[n] if n < len(NUM) else str(n), 'en-us')
        parts.append(('p', ipa))
        last = m.end()
    parts.append(('t', text[last:]))
    out = []
    for kind, s in parts:
        if kind == 't':
            s = s.strip()
            if not s:
                continue
            s = tok.phonemize(s, 'en-us').strip()
        out.append(s)
    ph = ' '.join(out)
    return re.sub(r'\s+([,.!?;:…])', r'\1', ph)


# ------------------------------------------------------------------ scripts
def parse(path):
    title, turns = '', []
    for ln in open(path, encoding='utf-8'):
        ln = ln.rstrip()
        if not ln.strip():
            continue
        if ln.startswith('# ') and not title:
            title = ln[2:].strip()
            continue
        m = re.match(r'^\s*\**([AB])\**\s*:\s*(.*)$', ln)
        if m:
            turns.append([m.group(1), m.group(2)])
        elif turns and not ln.startswith('#'):
            turns[-1][1] += ' ' + ln.strip()
    return title or os.path.splitext(os.path.basename(path))[0], [(s, t) for s, t in turns if t.strip()]


def render(k, path, mp3, track, subject):
    title, turns = parse(path)
    sr = 24000
    chunks = [np.zeros(int(sr * 0.6), dtype=np.float32)]
    for i, (spk, txt) in enumerate(turns):
        ph = to_phonemes(k.tokenizer, txt)
        if not ph:
            continue
        a, sr = k.create(ph, voice=VOICE[spk], speed=SPEED, is_phonemes=True)
        chunks.append(a.astype(np.float32))
        chunks.append(np.zeros(int(sr * TURN_GAP), dtype=np.float32))
    chunks.append(np.zeros(int(sr * 0.8), dtype=np.float32))
    audio = np.concatenate(chunks)
    peak = float(np.max(np.abs(audio))) or 1.0
    audio = (audio * min(1.0, 0.95 / peak) * 32767).astype('<i2')
    os.makedirs(os.path.dirname(mp3), exist_ok=True)
    tmp = mp3 + '.part.mp3'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 's16le', '-ar', str(sr), '-ac', '1', '-i', '-',
                    '-af', 'loudnorm=I=-16:TP=-1.5:LRA=11', '-ar', '24000',
                    '-c:a', 'libmp3lame', '-b:a', '48k', '-ac', '1',
                    '-metadata', f'title={title}', '-metadata', f'album={ALBUM.get(subject, "Revision podcasts")}',
                    '-metadata', 'artist=Revision podcast', '-metadata', f'track={track}', tmp],
                   input=audio.tobytes(), check=True)
    os.replace(tmp, mp3)
    return len(audio) / sr


def load_model():
    import onnxruntime as ort
    if 'CUDAExecutionProvider' in ort.get_available_providers():
        try:
            if hasattr(ort, 'preload_dlls'):
                ort.preload_dlls()
            ort.set_default_logger_severity(3)
            sess = ort.InferenceSession(MODEL, providers=['CUDAExecutionProvider', 'CPUExecutionProvider'])
            if sess.get_providers()[0] == 'CUDAExecutionProvider':
                print('Using the GPU')
                return Kokoro.from_session(sess, VOICES)
        except Exception as e:
            print('GPU not usable, using the CPU:', e)
    return Kokoro(MODEL, VOICES)


def main():
    if '--setup-only' in sys.argv:  # used by qaudio.py: just make the environment and download the model
        return
    force = '--force' in sys.argv
    base_url = next((a.split('=', 1)[1] for a in sys.argv if a.startswith('--url=')), '')
    only = [a for a in sys.argv[1:] if not a.startswith('--')]
    k = load_model()
    for subj in SUBJECTS:
        sdir = os.path.join(SCHOOL, 'notebooklm', subj, 'podcast scripts')
        odir = os.path.join(SCHOOL, 'notebooklm', subj, 'podcasts')
        scripts = sorted(glob.glob(os.path.join(sdir, '*.md')))
        for i, s in enumerate(scripts, 1):
            name = os.path.splitext(os.path.basename(s))[0]
            if only and not any(o.lower() in name.lower() for o in only):
                continue
            mp3 = os.path.join(odir, name + '.mp3')
            if not force and os.path.exists(mp3) and os.path.getmtime(mp3) > os.path.getmtime(s):
                continue
            t = time.time()
            dur = render(k, s, mp3, i, subj)
            print(f'{name}.mp3  {dur / 60:5.1f} min  ({time.time() - t:.0f}s)', flush=True)
        page(subj, sdir, odir, base_url)


# ------------------------------------------------------------------ player page and podcast feed
def duration(mp3):
    r = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', mp3],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def page(subj, sdir, odir, base_url=''):
    """index.html (players + transcripts, works from the folder or a web host) and, given a base URL, feed.xml"""
    from html import escape
    from email.utils import formatdate
    eps = []
    for s in sorted(glob.glob(os.path.join(sdir, '*.md'))):
        name = os.path.splitext(os.path.basename(s))[0]
        mp3 = os.path.join(odir, name + '.mp3')
        if os.path.exists(mp3):
            title, turns = parse(s)
            eps.append((name, title, turns, mp3, duration(mp3)))
    if not eps:
        return
    album = ALBUM.get(subj, 'Revision podcasts')
    who = {'A': 'Host 1', 'B': 'Host 2'}
    items = []
    for name, title, turns, mp3, dur in eps:
        src = escape(os.path.basename(mp3)).replace(' ', '%20')
        tr = ''.join(f'<p><b>{who[a]}:</b> {escape(t)}</p>' for a, t in turns)
        items.append(f'<li><h2>{escape(title)}</h2><div class="len">{dur / 60:.0f} min</div>'
                     f'<audio controls preload="none" src="{src}"></audio>'
                     f'<details><summary>Transcript</summary>{tr}</details></li>')
    css = ('body{font:16px/1.5 system-ui,sans-serif;max-width:46rem;margin:0 auto;padding:1rem;color:#222;background:#fafafa}'
           'h1{font-size:1.4rem}ul{list-style:none;padding:0}li{background:#fff;border:1px solid #ddd;border-radius:12px;'
           'padding:.8rem 1rem;margin:.8rem 0}h2{font-size:1.05rem;margin:0}.len{color:#777;font-size:.9rem}'
           'audio{width:100%;margin:.5rem 0}details p{margin:.4rem 0;font-size:.95rem}summary{cursor:pointer;color:#555}'
           '@media(prefers-color-scheme:dark){body{background:#111;color:#ddd}li{background:#1b1b1b;border-color:#333}}')
    feed_link = '<p><a href="feed.xml">Podcast feed</a>: add this link in a podcast app to get every episode.</p>' if base_url else ''
    html = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            f'content="width=device-width,initial-scale=1"><title>{escape(album)}</title><style>{css}</style></head><body>'
            f'<h1>{escape(album)}</h1><p>{len(eps)} episodes, made from the class slides and teacher\'s notes. '
            f'Two computer voices; the transcript is under each episode.</p>{feed_link}<ul>{"".join(items)}</ul></body></html>')
    open(os.path.join(odir, 'index.html'), 'w', encoding='utf-8').write(html)
    if not base_url:
        return
    base = base_url.rstrip('/') + '/'
    now = time.time()
    xi = []
    for i, (name, title, turns, mp3, dur) in enumerate(eps):
        url = base + os.path.basename(mp3).replace(' ', '%20')
        pub = formatdate(now - (len(eps) - i) * 60, usegmt=True)  # keeps app order = episode order
        xi.append(f'<item><title>{escape(title)}</title><enclosure url="{escape(url)}" length="{os.path.getsize(mp3)}" '
                  f'type="audio/mpeg"/><guid isPermaLink="false">{escape(name)}</guid><pubDate>{pub}</pubDate>'
                  f'<itunes:duration>{int(dur)}</itunes:duration><itunes:episode>{i + 1}</itunes:episode></item>')
    rss = ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">'
           f'<channel><title>{escape(album)}</title><link>{escape(base)}</link><language>en</language>'
           f'<description>Revision episodes made from class notes.</description><itunes:type>serial</itunes:type>'
           f'<itunes:explicit>false</itunes:explicit>{"".join(xi)}</channel></rss>\n')
    open(os.path.join(odir, 'feed.xml'), 'w', encoding='utf-8').write(rss)


if __name__ == '__main__':
    main()
