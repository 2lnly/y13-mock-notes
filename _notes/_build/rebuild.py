"""Rebuild the notes site after adding / changing files in physics/, cs/ or econ/.

    python3 _notes/_build/rebuild.py

Needs: LibreOffice (soffice) and Python 3. On first run it creates cache/venv and installs
python-pptx, pymupdf, pillow and lxml there. Only new or changed slide decks are re-converted.
"""
import os, sys, subprocess, glob

HERE = os.path.dirname(os.path.abspath(__file__))
VENV = os.path.join(HERE, 'cache', 'venv')
PY = os.path.join(VENV, 'bin', 'python')

if os.path.realpath(sys.executable) != os.path.realpath(PY) and not os.environ.get('NOTES_NO_VENV'):
    if not os.path.exists(PY):
        print('Creating virtual environment (first run only)...')
        subprocess.check_call([sys.executable, '-m', 'venv', VENV])
        subprocess.check_call([PY, '-m', 'pip', 'install', '-q', 'python-pptx', 'pymupdf', 'pillow', 'lxml'])
    os.execv(PY, [PY] + sys.argv)

sys.path.insert(0, HERE)
from common import SRC, OUT, SCRATCH, file_id
import pymupdf
from PIL import Image
pymupdf.TOOLS.mupdf_display_errors(False)

os.chdir(SRC)
decks = sorted(f for s in ('physics', 'cs', 'econ') for f in glob.glob(f'{s}/**/*.pptx', recursive=True))
stale = []
for rel in decks:
    first = os.path.join(OUT, 'slides', file_id(rel), '1.webp')
    if not os.path.exists(first) or os.path.getmtime(first) < os.path.getmtime(rel):
        stale.append(rel)
print(f'{len(decks)} slide decks, {len(stale)} new or changed')
for rel in stale:
    outdir = os.path.join(SCRATCH, 'pdf', os.path.dirname(rel))
    os.makedirs(outdir, exist_ok=True)
    print('  converting', rel)
    subprocess.run(['soffice', '--headless', '--norestore', '--convert-to', 'pdf', '--outdir', outdir, rel],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=1800)
    pdf = os.path.join(outdir, os.path.basename(rel)[:-5] + '.pdf')
    if not os.path.exists(pdf):
        print('    ! could not convert (slide pictures for this deck will be missing)')
        continue
    sdir = os.path.join(OUT, 'slides', file_id(rel))
    os.makedirs(sdir, exist_ok=True)
    for f in glob.glob(os.path.join(sdir, '*.webp')):
        os.remove(f)
    for i, page in enumerate(pymupdf.open(pdf), 1):
        zoom = 1280 / page.rect.width
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        Image.frombytes('RGB', (pix.width, pix.height), pix.samples).save(os.path.join(sdir, f'{i}.webp'), 'WEBP', quality=72, method=4)

subprocess.check_call([sys.executable, os.path.join(HERE, 'build.py')])
print('\nDone. Open', os.path.join(SRC, 'index.html'))
