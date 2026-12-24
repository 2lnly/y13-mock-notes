import re, os, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)                      # .../school/_notes
SRC = os.path.dirname(OUT)                       # .../school
SCRATCH = os.path.join(HERE, 'cache')            # pdf + text cache used during builds


def slugify(s):
    s = s.lower()
    s = re.sub(r'[^a-z0-9]+', '-', s).strip('-')
    return s or 'x'


def file_id(rel):
    """stable id for a source file: subject/slugified-name-shorthash"""
    parts = rel.split('/')
    subj = parts[0]
    base = os.path.splitext(parts[-1])[0]
    h = hashlib.md5(rel.encode()).hexdigest()[:5]
    return f"{subj}/{slugify(base)[:60]}-{h}"
