School Notes site — how it was made and how to update it
========================================================

Open  school/index.html  in a browser. Everything is local; no internet needed.

What is in _notes/
  p/          one page per file (slides, Word docs, PDFs, videos, images, text files)
  slides/     a picture of every original slide (shown next to the text, and in "Slides" view)
  media/      pictures / audio / video taken out of the slide decks and Word docs
  pdfpages/   page pictures for the PDFs
  assets/     style, script and the search index
  _build/     the scripts that generate all of the above

Your original files in physics/, cs/ and econ/ are never changed. Videos, images and
"Open original file" links point straight at them, so keep _notes/ and index.html next
to those folders.

To update after adding or changing notes:
    python3 _notes/_build/rebuild.py
(needs LibreOffice installed; first run sets up a small Python environment in _build/cache)
