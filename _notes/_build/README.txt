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
  Answering: every question has a "Write your answer" box. "Check my answer" opens the mark scheme
  with a tick box on each point; the ticks start as a guess from the highlighted keywords found in
  what you typed, and you correct them. Marks show on each question, under each statement, in the
  contents list and in the progress bar at the top, and the "Any progress" filter picks out questions
  you haven't answered or didn't get full marks on. Answers are saved in the browser (localStorage key
  notes-qbank-v1, keyed by a hash of each question's statement and wording, so adding or reordering
  questions keeps them); "Save to file" / "Load file" move them between devices.
  Listening: the Listen button opens a panel to choose what to hear: everything, whole topics or
  single subtopics, command terms (by level or one by one), marks, HL or not, progress, words, random
  or syllabus order, how many, and the thinking time. Each question is read out, then the thinking
  time (1 minute by default), a chime, then the answer and why it is the answer. The play button on a
  question plays from there on down the page. The browser remembers the choices (notes-qlisten-v1),
  the exact queue and position so "Carry on" resumes even a random run (notes-qsession-v1), and which
  questions you have heard (notes-qheard-v1, for "Skip questions I've already heard").
  Spoken scripts: _build/audio/<subtopic>.json, one entry per question
  {k (the question's key), skip, q, pts, why}; questions that only work on screen (long code, diagrams)
  have skip: true. Render them with  python qaudio.py  (same offline voice model as podcast.py, uses
  the GPU if there is one; about 25 minutes for everything). The MP3s go to <school>/cs-audio/ (with
  index.json: each clip's length, used for the time estimates), which is published with the site.
  The page plays them from ../../../cs-audio/, or from the address in _build/audio_base.txt if that
  file exists (a full URL where the cs-audio folder is hosted somewhere else).
  Size: the site plus audio is about 1.6 GB, over GitHub Pages' supported 1 GB (it still deploys, with
  a warning). If deploys start failing, move cs-audio to its own repo and put its URL in audio_base.txt.
  Spoken-text rules are at the top of qaudio.py.
