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

CS syllabus page (p/cs/syllabus.html, linked from the Computer Science box on the home page)
  Lists every syllabus statement found on the CS "Syllabus Content" slides, word for word,
  with links to the slides that explain it. Which slides go with which statement is set by
  hand in _build/syllabus.py (SLIDES and EXTRA near the top): edit that if you add decks,
  then run rebuild.py again. New statements that appear on slides show up automatically.

CS exam question bank (p/cs/questions.html, linked from the Computer Science box on the home page
and from every statement on the syllabus page)
  Practice questions on every syllabus statement of the 2027 IB CS guide, worded with the IB
  command terms (the official glossary is explained at the top of the page), each with a
  mark-scheme-style answer taken from the class slides; keywords are highlighted. No questions ask
  you to write code or SQL (the theory, traces and "what is the output" questions are there).
  The questions live in _build/questions/<subtopic>.json (A1.1.json ...), and the statement list in
  _build/questions/statements.json. Edit or add questions there, then run rebuild.py again.
  Text in those files: ==keyword== = highlighted, `code`, ``` code blocks, | markdown | tables |.
