(function () {
  'use strict';
  var ROOT = window.NOTES_ROOT || '';
  var docEl = document.documentElement;
  var $ = function (s, el) { return (el || document).querySelector(s); };
  var $$ = function (s, el) { return Array.prototype.slice.call((el || document).querySelectorAll(s)); };
  function store(k, v) { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } }

  /* ---------- theme ---------- */
  var themeBtn = $('.themebtn');
  if (themeBtn) themeBtn.addEventListener('click', function () {
    var dark = docEl.dataset.theme ? docEl.dataset.theme === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches;
    docEl.dataset.theme = dark ? 'light' : 'dark';
    store('notes-theme', docEl.dataset.theme);
  });

  /* ---------- notes / slides view toggle ---------- */
  var segBtns = $$('.seg button');
  function setMode(m) {
    docEl.dataset.mode = m;
    store('notes-mode', m);
    segBtns.forEach(function (b) { b.classList.toggle('on', b.dataset.mode === m); });
  }
  if (segBtns.length) {
    setMode(docEl.dataset.mode || 'notes');
    segBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        var cur = currentSection();
        setMode(b.dataset.mode);
        if (cur) cur.scrollIntoView();
      });
    });
  }

  /* ---------- table of contents ---------- */
  var tocBtn = $('.tocbtn');
  var toc = $('.toc');
  if (!toc && tocBtn) tocBtn.style.visibility = 'hidden';
  if (tocBtn) tocBtn.addEventListener('click', function () { document.body.classList.toggle('tocopen'); });
  var sections = $$('section.slide, section.pdfpage, section.subtopic');
  var tocLinks = {};
  $$('.toc a').forEach(function (a) { tocLinks[a.getAttribute('href').slice(1)] = a; });
  var activeId = null;
  function setActive(id) {
    if (id === activeId) return;
    if (activeId && tocLinks[activeId]) tocLinks[activeId].classList.remove('on');
    activeId = id;
    var a = tocLinks[id];
    if (a) {
      a.classList.add('on');
      var r = a.getBoundingClientRect(), tr = toc.getBoundingClientRect();
      if (r.top < tr.top + 40 || r.bottom > tr.bottom - 10) a.scrollIntoView({ block: 'center' });
    }
  }
  function currentSection() {
    var best = null;
    for (var i = 0; i < sections.length; i++) {
      var r = sections[i].getBoundingClientRect();
      if (r.top <= 120) best = sections[i]; else break;
    }
    return best || sections[0];
  }
  if (sections.length && toc) {
    var ticking = false;
    window.addEventListener('scroll', function () {
      if (ticking) return;
      ticking = true;
      requestAnimationFrame(function () { ticking = false; var s = currentSection(); if (s) setActive(s.id); });
    }, { passive: true });
    var s0 = currentSection(); if (s0) setActive(s0.id);
    toc.addEventListener('click', function (e) { if (e.target.closest('a')) document.body.classList.remove('tocopen'); });
  }
  var tf = $('.tocfilter');
  if (tf) tf.addEventListener('input', function () {
    var q = tf.value.trim().toLowerCase();
    $$('.toc li').forEach(function (li) {
      var id = li.firstElementChild.getAttribute('href').slice(1);
      var sec = document.getElementById(id);
      var hay = (li.textContent + ' ' + (q.length > 2 && sec ? sec.textContent : '')).toLowerCase();
      li.style.display = !q || hay.indexOf(q) >= 0 ? '' : 'none';
    });
  });

  /* ---------- syllabus page: filter + hide HL ---------- */
  var sf = $('.sylfilter:not(.qfilter)');
  if (sf) {
    var stEls = $$('.stmt'), subEls = $$('.subtopic'), topEls = $$('.topic');
    var hay = stEls.map(function (el) { return el.textContent.toLowerCase(); });
    var hlBox = $('.hltog input'), sCnt = $('.sylcount'), sNone = $('.sylnone');
    try { hlBox.checked = localStorage.getItem('notes-nohl') === '1'; } catch (e) {}
    var applySyl = function () {
      var q = sf.value.trim().toLowerCase(), words = q.split(/\s+/).filter(Boolean), noHL = hlBox.checked, shown = 0;
      stEls.forEach(function (el, i) {
        var ok = !(noHL && el.classList.contains('hl')) && words.every(function (w) { return hay[i].indexOf(w) >= 0; });
        el.hidden = !ok;
        if (ok) shown++;
      });
      subEls.forEach(function (s) { s.hidden = !s.querySelector('.stmt:not([hidden])'); });
      topEls.forEach(function (t) { t.hidden = !t.querySelector('.subtopic:not([hidden])'); });
      $$('.syltoc li').forEach(function (li) {
        var t = document.getElementById(li.firstElementChild.getAttribute('href').slice(1));
        li.hidden = !!(t && t.hidden);
      });
      sCnt.textContent = q || noHL ? shown + ' of ' + stEls.length + ' statements' : '';
      sNone.hidden = shown > 0;
    };
    sf.addEventListener('input', applySyl);
    hlBox.addEventListener('change', function () {
      try { localStorage.setItem('notes-nohl', hlBox.checked ? '1' : '0'); } catch (e) {}
      applySyl();
    });
    applySyl();
  }

  /* ---------- question bank: filter, command term, hide HL, progress, show answers, random question ---------- */
  var qf = $('.qfilter');
  if (qf) {
    var qMain = $('.qbank');
    var qEls = $$('.qbank .q'), qSt = $$('.qstmt'), qSub = $$('.qbank .subtopic'), qTop = $$('.qbank .topic');
    var qOf = qEls.map(function (el) { return el.closest('.qstmt'); });
    var qHay = qEls.map(function (el, i) { return (el.textContent + ' ' + $('.qsh', qOf[i]).textContent).toLowerCase(); });
    var qNP = qEls.map(function (el) { return $$('.pts > li', el).length; });
    var qTerm = $('.qterm'), qStat = $('.qstat'), qHL = $('.qbar .hltog input'), qAns = $('.anstog input'), qCnt = $('.qbar .sylcount'), qNo = $('.qbank .sylnone');
    var qIdx = {};
    qEls.forEach(function (el, i) { el._qi = i; qIdx[el.dataset.k] = i; });

    /* your answers, saved in this browser: one record per question, keyed by data-k.
       a = what you typed, t = the mark-scheme points you ticked, g = 1 while the ticks are still the keyword guess,
       c = 1 once you've checked it against the mark scheme, d = when it last changed */
    var QKEY = 'notes-qbank-v1', qData = {}, qSaveT = 0, qWarned = false;
    try { qData = JSON.parse(localStorage.getItem(QKEY) || '{}') || {}; } catch (e) { qData = {}; }
    var qFlush = function () {
      clearTimeout(qSaveT); qSaveT = 0;
      try { localStorage.setItem(QKEY, JSON.stringify(qData)); }
      catch (e) { if (!qWarned) { qWarned = true; alert('This browser would not save your answer (storage is full or blocked). Use "Save to file" to keep a copy.'); } }
    };
    var qSave = function () { clearTimeout(qSaveT); qSaveT = setTimeout(qFlush, 300); };
    window.addEventListener('pagehide', function () { if (qSaveT) qFlush(); });
    var qRec = function (el) {
      var k = el.dataset.k;
      return qData[k] || (qData[k] = { a: '', t: [], g: 1, c: 0, d: 0 });
    };
    var qTried = function (r) { return !!r && !!r.c && (!!(r.a || '').trim() || (r.t || []).length > 0); };
    var qScore = function (r, i) {
      var m = +qEls[i].dataset.m, n = qNP[i], t = (r.t || []).length;
      return n >= m ? Math.min(t, m) : Math.min(m, Math.round(t * m / n));
    };
    var qStatus = function (i) {
      var r = qData[qEls[i].dataset.k];
      if (!qTried(r)) return 'none';
      var s = qScore(r, i);
      return s >= +qEls[i].dataset.m ? 'full' : s > 0 ? 'part' : 'zero';
    };

    /* the keyword check: which highlighted mark-scheme keywords appear in what you typed */
    var STOP = {};
    ('the and for are its with that this from can has have was were will into than then they them their which when been but all any '
      + 'each one only also such more most very use used uses using way does done how what why who where there these those our you your')
      .split(' ').forEach(function (w) { STOP[w] = 1; });
    var qToks = function (s) {
      return s.toLowerCase().replace(/[’']s\b/g, '').replace(/[’']/g, '').split(/[^a-z0-9+#%]+/).filter(Boolean);
    };
    var qSig = function (w) { return /\d/.test(w) || w === 'not' || w === 'no' || (w.length >= 3 && !STOP[w]); };
    var qWord = function (a, b) {
      if (a === b) return true;
      var s = a.length <= b.length ? a : b, l = s === a ? b : a;
      if (/\d/.test(s) || l.length - s.length > 3) return false;
      if (s.length < 4) return l === s + 's' || l === s + 'es' || l === s + 'd' || l === s + 'ed';
      var st = s.replace(/(es|e|y|s)$/, '');
      return st.length >= 3 && l.indexOf(st) === 0;
    };
    var qPhrase = function (p, U, line) {
      var toks = qToks(p);
      if (!toks.length) return false;
      var sig = toks.filter(qSig);
      if (!sig.length) return line.indexOf(' ' + toks.join(' ') + ' ') >= 0;
      var got = sig.filter(function (w) { return U.some(function (u) { return qWord(w, u); }); }).length;
      return got >= (sig.length <= 2 ? sig.length : Math.ceil(sig.length * 0.6));
    };
    var qKw = function (kw, U, line) {
      var alts = [kw], m = kw.match(/^(.*?)\s*\(([A-Za-z0-9]{2,8})\)\s*(.*)$/), m2 = kw.match(/^([A-Z][A-Za-z0-9]{1,7})\s*\((.+)\)$/);
      if (m && /[A-Z].*[A-Z]/.test(m[2]) && m[1].trim()) alts.push(m[2], m[1] + ' ' + m[3]);
      if (m2 && /[A-Z].*[A-Z]/.test(m2[1])) alts.push(m2[1], m2[2]);
      return alts.some(function (a) { return qPhrase(a, U, line); });
    };
    /* colour the keywords and, while the ticks are still a guess, tick each point where you used at least half its keywords */
    var qGuess = function (el) {
      var r = qData[el.dataset.k], txt = r ? r.a || '' : '', has = !!txt.trim(), U = [], line = ' ', guess = [];
      if (has) {
        var tk = qToks(txt);
        line = ' ' + tk.join(' ') + ' ';
        tk.forEach(function (w) { if (U.indexOf(w) < 0) U.push(w); });
      }
      $$('.pts > li', el).forEach(function (li, j) {
        var ms = $$('mark', li), hit = 0;
        ms.forEach(function (mk) {
          var h = has && qKw(mk.textContent, U, line);
          mk.classList.toggle('kwy', h);
          mk.classList.toggle('kwn', has && !h);
          if (h) hit++;
        });
        if (has && ms.length && hit * 2 >= ms.length) guess.push(j);
      });
      if (r && r.g) r.t = guess;
    };

    /* the tick boxes and score line inside the mark scheme, made the first time it opens */
    var qBuild = function (el) {
      if (el._mk) return;
      el._mk = 1;
      $$('.pts > li', el).forEach(function (li, j) {
        var cb = document.createElement('input');
        cb.type = 'checkbox'; cb.className = 'tick';
        cb.setAttribute('aria-label', 'I made point ' + (j + 1));
        li.insertBefore(cb, li.firstChild);
        li.classList.add('tk');
      });
      var sc = document.createElement('div');
      sc.className = 'qscore';
      sc.innerHTML = '<span class="qsc"></span><button type="button" class="qnext">Next random question →</button>';
      var ul = $('.pts', el);
      ul.parentNode.insertBefore(sc, ul.nextSibling);
    };
    var qRender = function (el) {
      if (!el._mk) return;
      var r = qData[el.dataset.k], t = r ? r.t || [] : [], i = el._qi, m = +el.dataset.m;
      $$('.pts > li', el).forEach(function (li, j) { li.firstElementChild.checked = t.indexOf(j) >= 0; });
      var s = r ? qScore(r, i) : 0, sc = $('.qscore', el), has = !!(r && (r.a || '').trim());
      var why = !t.length && !has ? 'tick the points you made'
        : r.g && has ? 'a guess from your keywords, so fix the ticks' : s >= m ? 'full marks' : '';
      sc.classList.toggle('full', s >= m && t.length > 0);
      var cap = qNP[i] > m ? ' <span>· any ' + m + ' of the ' + qNP[i] + ' points</span>' : '';
      $('.qsc', sc).innerHTML = 'Your mark: <b>' + s + ' / ' + m + '</b>' + cap + (why ? ' <span>· ' + why + '</span>' : '');
    };

    /* the marks badge on the card, the line under each statement, the contents list and the progress panel */
    var qPt = $('.qpt'), qBar = $('.qpbar i');
    qSt.forEach(function (s) {
      s._qi = [];
      var p = $('.qmix', s);
      if (p) { s._my = document.createElement('span'); s._my.className = 'qmy'; p.appendChild(s._my); }
    });
    qEls.forEach(function (el, i) { qOf[i]._qi.push(i); });
    qSub.forEach(function (sub) {
      sub._qi = [];
      var a = $('.syltoc a[href="#' + sub.id + '"] .qc');
      if (a) { sub._qc = a; sub._n = a.textContent; }
    });
    var qSubOf = qEls.map(function (el) { var s = el.closest('.subtopic'); s._qi.push(el._qi); return s; });
    var qSum = function (list) {
      var n = 0, got = 0, max = 0;
      list.forEach(function (i) {
        var r = qData[qEls[i].dataset.k];
        if (!qTried(r)) return;
        n++; got += qScore(r, i); max += +qEls[i].dataset.m;
      });
      return { n: n, got: got, max: max };
    };
    var qCard = function (i) {
      var el = qEls[i], st = qStatus(i), b = $('.qmine', el);
      el.classList.remove('q-full', 'q-part', 'q-zero');
      if (st === 'none') { if (b) b.remove(); return; }
      el.classList.add('q-' + st);
      if (!b) {
        b = document.createElement('span'); b.className = 'qmine'; b.title = 'Your mark';
        var mk = $('.mk', el);
        mk.parentNode.insertBefore(b, mk);
      }
      b.textContent = qScore(qData[el.dataset.k], i) + '/' + el.dataset.m;
    };
    var qStmt = function (s) {
      if (!s._my) return;
      var x = qSum(s._qi);
      s._my.textContent = x.n ? ' · you: ' + x.n + ' answered, ' + x.got + '/' + x.max + ' marks' : '';
    };
    var qToc = function (sub) {
      if (!sub._qc) return;
      var x = qSum(sub._qi);
      sub._qc.textContent = x.n ? x.n + '/' + sub._n : sub._n;
      sub._qc.title = x.n ? x.n + ' of ' + sub._n + ' answered' : '';
    };
    var qTotals = function () {
      var all = qEls.map(function (el, i) { return i; }), x = qSum(all), full = 0;
      all.forEach(function (i) { if (qStatus(i) === 'full') full++; });
      qBar.style.width = (100 * x.n / qEls.length).toFixed(2) + '%';
      qPt.textContent = x.n
        ? 'Answered ' + x.n.toLocaleString() + ' of ' + qEls.length.toLocaleString() + ' questions · ' + x.got + ' of ' + x.max
          + ' marks (' + Math.round(100 * x.got / x.max) + '%) · ' + full + ' on full marks'
        : 'You haven\'t answered any questions yet. Answers you write and mark are saved in this browser.';
    };
    var qUpdate = function (i) { qCard(i); qStmt(qOf[i]); qToc(qSubOf[i]); qTotals(); };

    /* the write box: a button until you use it, so the page stays light */
    var qOpen = function (el, focus) {
      var box = $('.qa', el);
      if (!box.classList.contains('ed')) {
        box.classList.add('ed');
        box.innerHTML = '<textarea class="qtext" placeholder="Type your answer here. Aim for one clear point per mark." aria-label="Your answer"></textarea>'
          + '<div class="qact"><button type="button" class="qcheck">Check my answer</button><span class="qhint"></span>'
          + '<button type="button" class="qclear">Clear</button></div>';
        var r = qData[el.dataset.k], ta = $('textarea', box);
        if (r && r.a) { ta.value = r.a; ta.rows = Math.min(14, Math.max(3, r.a.split('\n').length + 1)); }
        else ta.rows = 3;
      }
      if (focus) $('textarea', box).focus();
    };
    qEls.forEach(function (el, i) {
      var d = $('details.ans', el), box = document.createElement('div');
      box.className = 'qa';
      box.innerHTML = '<button type="button" class="qwrite">✎ Write your answer</button>';
      d.parentNode.insertBefore(box, d);
      var r = qData[el.dataset.k];
      if (r && (r.a || '').trim()) qOpen(el, false);
      if (r) { qGuess(el); qCard(i); }
    });
    qSt.forEach(qStmt);
    qSub.forEach(qToc);
    qTotals();

    var qGrow = function (ta) {
      ta.style.height = 'auto';
      ta.style.height = Math.min(ta.scrollHeight + 2, 520) + 'px';
    };
    var qTick = function (el) {
      var r = qRec(el);
      r.t = $$('.pts > li', el).map(function (li, j) { return li.firstElementChild.checked ? j : -1; }).filter(function (j) { return j >= 0; });
      r.g = 0; r.c = 1; r.d = Date.now();
      qSave(); qRender(el); qUpdate(el._qi);
    };
    var qRand = function () {
      var vis = qEls.filter(function (el) { return !el.hidden; });
      if (!vis.length) return;
      var el = vis[Math.floor(Math.random() * vis.length)];
      var d = $('details.ans', el);
      if (d) d.open = false;
      el.scrollIntoView({ block: 'center' });
      el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash');
      history.replaceState(null, '', '#' + el.id);
    };
    qMain.addEventListener('click', function (e) {
      var t = e.target, el = t.closest('.q');
      if (!el) return;
      if (t.closest('.qwrite')) { qOpen(el, true); return; }
      if (t.closest('.qcheck')) {
        var d = $('details.ans', el), r = qData[el.dataset.k];
        if (r && (r.a || '').trim()) { r.c = 1; r.d = Date.now(); qSave(); }
        if (!d.open) d.open = true;
        else { qGuess(el); qRender(el); qUpdate(el._qi); }
        setTimeout(function () { var sc = $('.qscore', el) || d; sc.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); }, 30);
        return;
      }
      if (t.closest('.qclear')) {
        var rc = qData[el.dataset.k];
        if (rc && (rc.a || '').length > 40 && !confirm('Clear your answer and ticks for this question?')) return;
        delete qData[el.dataset.k];
        qSave();
        var ta = $('.qtext', el);
        if (ta) { ta.value = ''; ta.style.height = ''; ta.focus(); }
        qGuess(el); qRender(el); qUpdate(el._qi);
        return;
      }
      if (t.closest('.qnext')) { qRand(); return; }
      var li = t.closest('li.tk');
      if (li && !t.closest('input, a, button, summary') && !String(window.getSelection()).trim()) {
        li.firstElementChild.checked = !li.firstElementChild.checked;
        qTick(el);
      }
    });
    qMain.addEventListener('change', function (e) {
      if (e.target.classList && e.target.classList.contains('tick')) qTick(e.target.closest('.q'));
    });
    qMain.addEventListener('input', function (e) {
      var ta = e.target;
      if (!ta.classList || !ta.classList.contains('qtext')) return;
      var el = ta.closest('.q'), r = qRec(el);
      r.a = ta.value; r.d = Date.now();
      if (!r.a.trim() && !(r.t || []).length) delete qData[el.dataset.k];
      qGrow(ta);
      qGuess(el); qRender(el);
      if (r.c) qUpdate(el._qi);
      qSave();
      var h = $('.qhint', el);
      h.textContent = 'Saved on this device';
    });
    document.addEventListener('toggle', function (e) {
      var d = e.target;
      if (!d.classList || !d.classList.contains('ans') || !d.open) return;
      var el = d.closest('.q');
      if (!el || el._qi === undefined) return;
      qBuild(el);
      var r = qData[el.dataset.k];
      if (r && (r.a || '').trim() && !r.c) { r.c = 1; r.d = Date.now(); qSave(); }
      qGuess(el); qRender(el);
      if (r) qUpdate(el._qi);
    }, true);

    /* save to a file / load a file / clear everything */
    $('.qexp').addEventListener('click', function () {
      if (qSaveT) qFlush();
      var day = new Date().toISOString().slice(0, 10);
      var blob = new Blob([JSON.stringify({ kind: 'cs-question-bank-answers', version: 1, saved: new Date().toISOString(), answers: qData })],
        { type: 'application/json' });
      var a = document.createElement('a');
      a.href = URL.createObjectURL(blob);
      a.download = 'cs-question-bank-answers-' + day + '.json';
      document.body.appendChild(a); a.click();
      setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 2000);
    });
    var qImp = $('.qimp input');
    qImp.addEventListener('change', function () {
      var f = qImp.files && qImp.files[0];
      if (!f) return;
      var rd = new FileReader();
      rd.onload = function () {
        var A, n = 0, skip = 0;
        try { A = JSON.parse(rd.result).answers; } catch (e) { A = null; }
        if (!A || typeof A !== 'object') { alert('That file isn\'t a saved answers file from this page.'); return; }
        Object.keys(A).forEach(function (k) {
          var r = A[k], mine = qData[k];
          if (!r || typeof r !== 'object' || !(k in qIdx)) { skip++; return; }
          if (mine && (+mine.d || 0) > (+r.d || 0)) { skip++; return; }
          qData[k] = { a: String(r.a || '').slice(0, 20000), t: (Array.isArray(r.t) ? r.t : []).filter(function (j) { return j === (j | 0) && j >= 0 && j < 60; }),
                       g: r.g ? 1 : 0, c: r.c ? 1 : 0, d: +r.d || 0 };
          n++;
        });
        qFlush();
        alert('Loaded ' + n + ' answer' + (n === 1 ? '' : 's') + (skip ? ' (kept ' + skip + ' newer or unknown ones as they were)' : '') + '.');
        location.reload();
      };
      rd.readAsText(f);
      qImp.value = '';
    });
    $('.qreset').addEventListener('click', function () {
      if (!Object.keys(qData).length) return;
      if (!confirm('Delete all your saved answers and marks on this device? Save to file first if you want to keep them.')) return;
      qData = {};
      qFlush();
      location.reload();
    });

    /* filters */
    try { qHL.checked = localStorage.getItem('notes-nohl') === '1'; } catch (e) {}
    var qStOK = function (want, st) {
      return !want || (want === 'none' ? st === 'none' : want === 'tried' ? st !== 'none' : want === 'full' ? st === 'full' : st === 'zero' || st === 'part');
    };
    var applyQ = function () {
      var q = qf.value.trim().toLowerCase(), words = q.split(/\s+/).filter(Boolean), term = qTerm.value, noHL = qHL.checked, want = qStat.value, shown = 0;
      qEls.forEach(function (el, i) {
        var ok = !(noHL && qOf[i].classList.contains('hl')) && (!term || el.getAttribute('data-cmd') === term) &&
          words.every(function (w) { return qHay[i].indexOf(w) >= 0; }) && qStOK(want, qStatus(i));
        el.hidden = !ok;
        if (ok) shown++;
      });
      qSt.forEach(function (s) {
        s.hidden = (noHL && s.classList.contains('hl')) || (!!(q || term || want) && !s.querySelector('.q:not([hidden])'));
      });
      qSub.forEach(function (s) { s.hidden = !s.querySelector('.qstmt:not([hidden])'); });
      qTop.forEach(function (t) { t.hidden = !t.querySelector('.subtopic:not([hidden])'); });
      $$('.syltoc li').forEach(function (li) {
        var t = document.getElementById(li.firstElementChild.getAttribute('href').slice(1));
        li.hidden = !!(t && t.hidden);
      });
      qCnt.textContent = (q || term || noHL || want ? shown + ' of ' : '') + qEls.length + ' questions';
      qNo.hidden = shown > 0;
    };
    qf.addEventListener('input', applyQ);
    qTerm.addEventListener('change', applyQ);
    qStat.addEventListener('change', applyQ);
    qHL.addEventListener('change', function () {
      try { localStorage.setItem('notes-nohl', qHL.checked ? '1' : '0'); } catch (e) {}
      applyQ();
    });
    qAns.addEventListener('change', function () {
      $$('.qbank details.ans').forEach(function (d) { d.open = qAns.checked; });
    });
    $('.qrand').addEventListener('click', qRand);
    applyQ();

    /* ---------- listen: each question read out, thinking time, then a chime, the answer and why ---------- */
    var qLis = $('.qlisten'), qPl = $('.qplayer'), qLs = $('.qlset');
    if (qLis && qPl && qLs) {
      var AB = qMain.getAttribute('data-audio-base') || '';
      var SETK = 'notes-qlisten-v1', SESK = 'notes-qsession-v1', HEARDK = 'notes-qheard-v1';
      var lsGet = function (k, d) { try { var v = JSON.parse(localStorage.getItem(k)); return v === null || v === undefined ? d : v; } catch (e) { return d; } };
      var lsPut = function (k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
      var au = new Audio(), auNext = new Audio();
      au.preload = 'auto'; auNext.preload = 'auto';
      var plQ = [], plI = -1, plPh = '', plOn = false, plSes = null;
      var pThink = $('.qpthink', qPl), pFol = $('.qpfollow input', qPl);
      var pNow = $('.qpnow', qPl), pPhase = $('.qpphase', qPl), pSkip = $('.qpskip', qPl), pPos = $('.qppos', qPl), pBar = $('.qpbar i', qPl);
      // the setup panel
      var lsA = $('.qlsa', qLs), lsT = $$('input[data-t]', qLs), lsS = $$('input[data-s]', qLs);
      var lsTerm = $$('.qlslv .chip input', qLs), lsMk = $$('.qlsmk input', qLs);
      var lsNoHL = $('.qlsnohl', qLs), lsFresh = $('.qlsfresh', qLs), lsProg = $('.qlsprog', qLs), lsWords = $('.qlswords', qLs);
      var lsOrd = $$('input[name=qlsord]', qLs), lsCount = $('.qlscount', qLs), lsThink = $('.qlsthink', qLs);
      var lsSum = $('.qlssum', qLs), lsGo = $('.qlsgo', qLs), lsHeard = $('.qlsheard', qLs), lsRes = $('.qlsres', qLs), lsResT = $('.qlsrest', qLs);
      var heard = lsGet(HEARDK, {});
      if (!heard || typeof heard !== 'object') heard = {};
      var auLen = qEls.map(function (el) { var p = (el.getAttribute('data-au') || '').split(' '); return (+p[0] || 0) + (+p[1] || 0); });
      var lsSubOf = qEls.map(function (el) { var s = el.closest('.subtopic'); return s ? s.id : ''; });
      var sOf = function (c) { return c.getAttribute('data-s'); };
      var inT = function (t) { return lsS.filter(function (x) { return sOf(x).indexOf(t + '.') === 0; }); };
      var mGroup = function (m) { m = +m; return m <= 4 ? String(m) : m <= 6 ? '5-6' : '7+'; };
      var shuffle = function (a) { for (var j = a.length - 1; j > 0; j--) { var r = Math.floor(Math.random() * (j + 1)), t = a[j]; a[j] = a[r]; a[r] = t; } return a; };

      try { pFol.checked = localStorage.getItem('notes-qfollow') !== '0'; } catch (e) {}
      var think0 = '60';
      try { think0 = localStorage.getItem('notes-qthink') || '60'; } catch (e) {}
      pThink.value = think0; if (!pThink.value) pThink.value = '60';
      lsThink.value = pThink.value;
      var setThink = function (v) {
        pThink.value = v; lsThink.value = v;
        try { localStorage.setItem('notes-qthink', v); } catch (e) {}
      };

      /* what is chosen. Topics, terms and marks are saved as what is left OUT, so anything new later is in by default */
      var lsRead = function () {
        var off = function (L, f) { return L.filter(function (c) { return !c.checked; }).map(f); };
        return {
          xs: off(lsS, sOf), xt: off(lsTerm, function (c) { return c.value; }), xm: off(lsMk, function (c) { return c.value; }),
          nohl: lsNoHL.checked, fresh: lsFresh.checked, prog: lsProg.value, words: lsWords.value,
          ord: (lsOrd.filter(function (r) { return r.checked; })[0] || {}).value || 'rand', n: lsCount.value
        };
      };
      var lsLoad = function (S) {
        var has = function (L, v) { return Array.isArray(L) && L.indexOf(v) >= 0; };
        lsS.forEach(function (c) { c.checked = !has(S.xs, sOf(c)); });
        lsTerm.forEach(function (c) { c.checked = !has(S.xt, c.value); });
        lsMk.forEach(function (c) { c.checked = !has(S.xm, c.value); });
        lsNoHL.checked = !!S.nohl; lsFresh.checked = !!S.fresh;
        lsProg.value = S.prog || ''; if (lsProg.selectedIndex < 0) lsProg.value = '';
        lsWords.value = typeof S.words === 'string' ? S.words : '';
        lsOrd.forEach(function (r) { r.checked = r.value === (S.ord === 'seq' ? 'seq' : 'rand'); });
        lsCount.value = String(S.n || '0'); if (lsCount.selectedIndex < 0) lsCount.value = '0';
      };
      var saved = lsGet(SETK, null);
      if (saved && typeof saved === 'object') lsLoad(saved);
      else lsNoHL.checked = qHL.checked;   // first time: same as the page's "Hide HL only"
      var lsSave = function () { lsPut(SETK, lsRead()); };

      var lsOK = function (i, S, words) {
        var el = qEls[i];
        if (!el.hasAttribute('data-au')) return false;
        if (S.xt.indexOf(el.getAttribute('data-cmd')) >= 0 || S.xm.indexOf(mGroup(el.dataset.m)) >= 0) return false;
        if (S.nohl && qOf[i].classList.contains('hl')) return false;
        if (S.fresh && heard[el.dataset.k]) return false;
        if (S.prog && !qStOK(S.prog, qStatus(i))) return false;
        for (var w = 0; w < words.length; w++) if (qHay[i].indexOf(words[w]) < 0) return false;
        return true;
      };
      // the questions that match, in page order, and how many match in each subtopic (for the counts next to each box)
      var lsPick = function () {
        var S = lsRead(), words = S.words.trim().toLowerCase().split(/\s+/).filter(Boolean), per = {}, list = [];
        qEls.forEach(function (el, i) {
          if (!lsOK(i, S, words)) return;
          var s = lsSubOf[i];
          per[s] = (per[s] || 0) + 1;
          if (S.xs.indexOf(s) < 0) list.push(i);
        });
        return { S: S, per: per, list: list };
      };
      var fmtLong = function (s) {
        var m = Math.max(1, Math.round(s / 60));
        return m < 60 ? m + ' min' : Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + m % 60 + ' min' : '');
      };
      var lsWhat = function (S) {
        var on = lsS.filter(function (c) { return c.checked; });
        var parts = [];
        if (on.length === lsS.length) parts.push('everything');
        else {
          lsT.forEach(function (t) {
            var subs = inT(t.getAttribute('data-t')), sel = subs.filter(function (c) { return c.checked; });
            if (sel.length === subs.length) parts.push(t.getAttribute('data-t'));
            else sel.forEach(function (c) { parts.push(sOf(c)); });
          });
          if (parts.length > 5) parts = parts.slice(0, 4).concat(['and ' + (parts.length - 4) + ' more']);
        }
        return parts.join(', ') + (S.ord === 'seq' ? ' · syllabus order' : ' · random order');
      };
      var lsRefresh = function () {
        var P = lsPick(), per = P.per, tot = 0;
        lsS.forEach(function (c) { $('.qlsn', c.closest('li')).textContent = per[sOf(c)] || 0; });
        lsT.forEach(function (c) {
          var subs = inT(c.getAttribute('data-t')), on = 0, n = 0;
          subs.forEach(function (x) { if (x.checked) on++; n += per[sOf(x)] || 0; });
          c.checked = on === subs.length; c.indeterminate = on > 0 && on < subs.length;
          $('.qlsn', c.closest('.qlsrow')).textContent = n;
          tot += n;
        });
        var onAll = lsS.filter(function (c) { return c.checked; }).length;
        lsA.checked = onAll === lsS.length; lsA.indeterminate = onAll > 0 && onAll < lsS.length;
        $('.qlsn', lsA.closest('.qlsrow')).textContent = tot;
        var n = P.list.length, cap = +P.S.n || 0, k = cap ? Math.min(cap, n) : n, secs = 0;
        P.list.forEach(function (i) { secs += auLen[i]; });
        secs = n ? secs / n * k + k * (+lsThink.value || 0) : 0;
        lsSum.textContent = k ? k + ' question' + (k === 1 ? '' : 's') + (secs ? ' · about ' + fmtLong(secs) : '') +
          (cap && n > cap ? ' (out of ' + n + ')' : '') : onAll ? 'No questions match these choices' : 'Pick at least one topic';
        lsGo.disabled = !k;
        var hn = Object.keys(heard).filter(function (key) { return key in qIdx; }).length;
        lsHeard.innerHTML = hn ? hn + ' heard so far · <button type="button" class="qlshr">forget them</button>' : '';
        return P;
      };
      var lsOpen = function () {
        lsThink.value = pThink.value;
        var ses = lsGet(SESK, null), ok = !plOn && ses && Array.isArray(ses.keys) && +ses.i >= 0 && +ses.i < ses.keys.length;
        lsRes.hidden = !ok;
        if (ok) lsResT.textContent = 'Question ' + (+ses.i + 1) + ' of ' + ses.keys.length + (ses.what ? ' · ' + ses.what : '');
        lsRefresh();
        if (qLs.showModal) { if (!qLs.open) qLs.showModal(); } else qLs.setAttribute('open', '');
      };
      var lsClose = function () { if (qLs.close && qLs.open) qLs.close(); else qLs.removeAttribute('open'); };

      qLs.addEventListener('change', function (e) {
        var c = e.target;
        if (c === lsA) lsS.forEach(function (x) { x.checked = lsA.checked; });
        else if (c.hasAttribute('data-t')) inT(c.getAttribute('data-t')).forEach(function (x) { x.checked = c.checked; });
        else if (c === lsThink) setThink(lsThink.value);
        lsSave(); lsRefresh();
      });
      lsWords.addEventListener('input', function () { lsSave(); lsRefresh(); });
      qLs.addEventListener('click', function (e) {
        if (e.target === qLs) { lsClose(); return; }   // the dimmed area around the panel
        var b = e.target.closest('button');
        if (!b) return;
        if (b.classList.contains('qlsexp')) {
          var ul = $('.qlssubs', b.closest('.qlst'));
          ul.hidden = !ul.hidden;
          b.setAttribute('aria-expanded', String(!ul.hidden));
        } else if (b.classList.contains('qlslvb')) {
          var lv = b.getAttribute('data-lv'), cs = lsTerm.filter(function (c) { return c.getAttribute('data-lv') === lv; });
          var allOn = cs.every(function (c) { return c.checked; });
          cs.forEach(function (c) { c.checked = !allOn; });
          lsSave(); lsRefresh();
        } else if (b.classList.contains('qlshr')) {
          if (confirm('Forget which questions you have heard? "Skip questions I\'ve already heard" will then include all of them again.')) {
            heard = {}; lsPut(HEARDK, heard); lsRefresh();
          }
        } else if (b.classList.contains('qlsx')) lsClose();
        else if (b === lsGo) lsStart();
        else if (b.classList.contains('qlscont')) plResume();
      });

      /* the player */
      var src = function (el, ph) {
        return AB + (ph === 't' ? 'silence-' + pThink.value : el.dataset.k + '-' + ph) + '.mp3';
      };
      var label = function (el) {
        return el.id.replace(/-q(\d+)$/, ' Q$1') + ' · ' + el.getAttribute('data-cmd') + ' · ' + el.dataset.m + ' mark' + (el.dataset.m === '1' ? '' : 's');
      };
      var fmt = function (s) { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ':' + ('0' + s % 60).slice(-2); };
      var plUI = function () {
        var el = plQ[plI];
        if (!el) return;
        pNow.textContent = label(el);
        pNow.setAttribute('href', '#' + el.id);
        pPos.textContent = (plI + 1) + ' of ' + plQ.length;
        pSkip.hidden = plPh !== 't';
        qPl.classList.toggle('paused', au.paused);
        if (plPh !== 't') pPhase.textContent = plPh === 'q' ? 'Question' : 'Answer and why';
        if ('mediaSession' in navigator && window.MediaMetadata) {
          navigator.mediaSession.metadata = new MediaMetadata({
            title: label(el), artist: plPh === 'q' ? 'Question' : plPh === 't' ? 'Thinking time' : 'Answer and why',
            album: 'CS exam question bank'
          });
        }
      };
      var plMark = function (el) {
        qEls.forEach(function (x) { x.classList.remove('playing'); });
        el.classList.add('playing');
        if (pFol.checked && !el.hidden) el.scrollIntoView({ block: 'center', behavior: 'smooth' });
      };
      var plGo = function (i, ph) {
        if (i < 0 || i >= plQ.length) return;
        var el = plQ[i], newQ = i !== plI;
        plI = i; plPh = ph;
        if (ph === 'q' && newQ) {
          plMark(el);
          var d = $('details.ans', el);
          if (d && pFol.checked) d.open = false;
          if (plSes) { plSes.i = i; lsPut(SESK, plSes); }
        }
        if (ph === 'a' && pFol.checked) { var d2 = $('details.ans', el); if (d2) d2.open = true; }
        au.src = src(el, ph);
        var p = au.play();
        if (p && p.catch) p.catch(function () { qPl.classList.add('paused'); });
        // fetch the next clip early so there is no gap on a slow connection
        var nx = ph === 'q' ? (+pThink.value ? src(el, 't') : src(el, 'a')) : ph === 't' ? src(el, 'a') : plQ[i + 1] ? src(plQ[i + 1], 'q') : '';
        if (nx && auNext.getAttribute('src') !== nx) { auNext.setAttribute('src', nx); auNext.load(); }
        plUI();
      };
      var plHeard = function () {
        var el = plQ[plI];
        if (el && plPh === 'a') { heard[el.dataset.k] = Date.now(); lsPut(HEARDK, heard); }
      };
      var plDone = function () {
        plPh = 'done';
        pPhase.textContent = 'Finished all ' + plQ.length + ' question' + (plQ.length === 1 ? '' : 's');
        pSkip.hidden = true; qPl.classList.add('paused');
        if (plSes) { plSes.i = plQ.length; lsPut(SESK, plSes); }
      };
      var plNextPhase = function () {
        if (plPh === 'q') plGo(plI, +pThink.value ? 't' : 'a');
        else if (plPh === 't') plGo(plI, 'a');
        else if (plPh === 'a') { plHeard(); if (plI + 1 < plQ.length) plGo(plI + 1, 'q'); else plDone(); }
      };
      au.addEventListener('ended', plNextPhase);
      au.addEventListener('play', plUI);
      au.addEventListener('pause', plUI);
      au.addEventListener('timeupdate', function () {
        var d = au.duration || 0;
        pBar.style.width = d ? (100 * au.currentTime / d).toFixed(1) + '%' : '0';
        if (plPh === 't' && d) pPhase.textContent = 'Thinking time · ' + fmt(d - au.currentTime) + ' left';
      });
      au.addEventListener('error', function () {
        if (!plOn || !au.getAttribute('src')) return;
        pPhase.textContent = 'Couldn\'t load the audio. Check your connection, or this copy of the site may not have the audio files.';
        qPl.classList.add('paused');
      });
      var plBegin = function (list, start, what) {
        if (!list.length) return;
        plQ = list; plOn = true; plI = -1;
        plSes = { keys: list.map(function (el) { return el.dataset.k; }), i: start, what: what || '', t: Date.now() };
        lsPut(SESK, plSes);
        qPl.hidden = false;
        document.body.classList.add('qplaying');
        plGo(start, 'q');
      };
      var lsStart = function () {
        var P = lsRefresh(), L = P.list.map(function (i) { return qEls[i]; }), cap = +P.S.n || 0;
        if (!L.length) return;
        if (P.S.ord !== 'seq') shuffle(L);
        if (cap) L = L.slice(0, cap);
        lsClose();
        plBegin(L, 0, lsWhat(P.S));
      };
      var plResume = function () {
        var ses = lsGet(SESK, null), list = [], start = -1;
        if (!ses || !Array.isArray(ses.keys)) return;
        ses.keys.forEach(function (k, j) {
          var i = qIdx[k];
          if (i === undefined || !qEls[i].hasAttribute('data-au')) return;
          list.push(qEls[i]);
          if (start < 0 && j >= +ses.i) start = list.length - 1;
        });
        if (start < 0) { lsRes.hidden = true; return; }
        lsClose();
        plBegin(list, start, ses.what);
      };
      var plStop = function () {
        plOn = false; au.pause(); au.removeAttribute('src'); au.load();
        qPl.hidden = true;
        document.body.classList.remove('qplaying');
        qEls.forEach(function (x) { x.classList.remove('playing'); });
      };
      var plToggle = function () { if (plPh === 'done') plGo(0, 'q'); else if (au.paused) au.play(); else au.pause(); };
      var plPrev = function () {
        if (plPh === 'q' && au.currentTime > 3) { au.currentTime = 0; au.play(); } else plGo(Math.max(0, plI - (plPh === 'q' ? 1 : 0)), 'q');
      };
      var plNext = function () {
        if (plPh === 'a' && au.duration && au.currentTime > au.duration / 2) plHeard();
        if (plI + 1 < plQ.length) plGo(plI + 1, 'q');
      };
      pThink.addEventListener('change', function () { setThink(pThink.value); if (plPh === 't') plGo(plI, 't'); });
      pFol.addEventListener('change', function () { try { localStorage.setItem('notes-qfollow', pFol.checked ? '1' : '0'); } catch (e) {} });
      qLis.addEventListener('click', lsOpen);
      $('.qpset', qPl).addEventListener('click', lsOpen);
      $('.qptog', qPl).addEventListener('click', plToggle);
      $('.qpprev', qPl).addEventListener('click', plPrev);
      $('.qpnext', qPl).addEventListener('click', plNext);
      pSkip.addEventListener('click', function () { if (plPh === 't') plGo(plI, 'a'); });
      $('.qpclose', qPl).addEventListener('click', plStop);
      pNow.addEventListener('click', function (e) { e.preventDefault(); var el = plQ[plI]; if (el) el.scrollIntoView({ block: 'center', behavior: 'smooth' }); });
      if ('mediaSession' in navigator) {
        var ms = navigator.mediaSession;
        try {
          ms.setActionHandler('play', function () { au.play(); });
          ms.setActionHandler('pause', function () { au.pause(); });
          ms.setActionHandler('nexttrack', plNext);
          ms.setActionHandler('previoustrack', plPrev);
          ms.setActionHandler('seekforward', function () { if (plPh === 't') plGo(plI, 'a'); });
        } catch (e) {}
      }
      // a play button on every question that has audio: plays from there on down the page (what the page filter shows)
      var tplB = document.createElement('button');
      tplB.type = 'button'; tplB.className = 'qplay'; tplB.title = 'Listen from this question';
      tplB.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 4v16l13-8z" fill="currentColor"/></svg>';
      qEls.forEach(function (el) {
        if (!el.hasAttribute('data-au')) return;
        var b = tplB.cloneNode(true), mk = $('.mk', el);
        b.setAttribute('aria-label', 'Listen from ' + el.id);
        mk.parentNode.insertBefore(b, mk.nextSibling);
      });
      qMain.addEventListener('click', function (e) {
        var b = e.target.closest('.qplay');
        if (!b) return;
        var card = b.closest('.q'), vis = qEls.filter(function (el) { return !el.hidden && el.hasAttribute('data-au'); }), at = vis.indexOf(card);
        if (at < 0) { vis.unshift(card); at = 0; }
        plBegin(vis, at, 'from ' + card.id.replace(/-q(\d+)$/, ' Q$1') + ' down the page');
      });
    }
  }

  /* ---------- lightbox ---------- */
  var lb = $('.lightbox');
  var lbItems = $$('a.thumb, a.pimg');
  var lbIdx = -1;
  function lbShow(i) {
    if (i < 0 || i >= lbItems.length) return;
    lbIdx = i;
    var a = lbItems[i];
    $('img', lb).src = a.getAttribute('href');
    var sec = a.closest('section');
    $('.lb-cap', lb).textContent = (sec ? $('.snum', sec).textContent : '') + '   ·   ' + (i + 1) + ' / ' + lbItems.length + '   ·   ← → to move, Esc to close';
    lb.hidden = false;
  }
  function lbHide() { lb.hidden = true; if (lbIdx >= 0) { var sec = lbItems[lbIdx].closest('section'); if (sec) sec.scrollIntoView({ block: 'start' }); } lbIdx = -1; }
  lbItems.forEach(function (a, i) {
    a.addEventListener('click', function (e) { if (e.ctrlKey || e.metaKey) return; e.preventDefault(); lbShow(i); });
  });
  if (lb) {
    $('.lb-close', lb).addEventListener('click', lbHide);
    $('.lb-prev', lb).addEventListener('click', function () { lbShow(lbIdx - 1); });
    $('.lb-next', lb).addEventListener('click', function () { lbShow(lbIdx + 1); });
    lb.addEventListener('click', function (e) { if (e.target === lb) lbHide(); });
  }

  /* ---------- keyboard ---------- */
  document.addEventListener('keydown', function (e) {
    var tag = (e.target.tagName || '').toLowerCase();
    var typing = tag === 'input' || tag === 'textarea';
    if (lb && !lb.hidden) {
      if (e.key === 'Escape') lbHide();
      else if (e.key === 'ArrowRight') lbShow(lbIdx + 1);
      else if (e.key === 'ArrowLeft') lbShow(lbIdx - 1);
      return;
    }
    if (typing) return;
    if (e.key === '/') { e.preventDefault(); var si = $('.search input'); if (si) si.focus(); }
    else if ((e.key === 'j' || e.key === 'k') && sections.length) {
      var cur = currentSection(); var i = sections.indexOf(cur);
      var nx = sections[Math.max(0, Math.min(sections.length - 1, i + (e.key === 'j' ? 1 : -1)))];
      if (nx) nx.scrollIntoView();
    }
  });

  /* ---------- global search ---------- */
  var sInput = $('.search input'), sBox = $('.search .results');
  var loaded = false, loading = false, prepared = null, pendingQ = null;
  var SUBJ = { physics: 'Physics', cs: 'Comp Sci', econ: 'Econ' };
  function loadIndex(cb) {
    if (loaded) return cb();
    pendingQ = cb;
    if (loading) return;
    loading = true;
    var sc = document.createElement('script');
    sc.src = ROOT + 'assets/search-index.js';
    sc.onload = function () {
      loaded = true;
      prepared = window.NOTES_INDEX.map(function (e) {
        var f = window.NOTES_FILES[e[0]];
        return { e: e, f: f, hay: (f[1] + ' \n' + e[2] + ' \n' + e[3]).toLowerCase(), lab: (f[1] + ' ' + e[2]).toLowerCase() };
      });
      if (pendingQ) pendingQ();
    };
    sc.onerror = function () { sBox.innerHTML = '<div class="rinfo">Could not load the search index.</div>'; sBox.hidden = false; };
    document.head.appendChild(sc);
  }
  function escH(s) { return s.replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function snippet(text, words) {
    var low = text.toLowerCase(), pos = -1;
    for (var i = 0; i < words.length; i++) { pos = low.indexOf(words[i]); if (pos >= 0) break; }
    var start = Math.max(0, pos - 60), s = text.slice(start, start + 220).replace(/\s+/g, ' ');
    var h = escH(s);
    words.forEach(function (w) {
      if (!w) return;
      h = h.replace(new RegExp('(' + w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi'), '<mark>$1</mark>');
    });
    return (start > 0 ? '… ' : '') + h;
  }
  var selIdx = -1;
  function runSearch() {
    var q = sInput.value.trim().toLowerCase();
    selIdx = -1;
    if (q.length < 2) { sBox.hidden = true; sBox.innerHTML = ''; return; }
    loadIndex(function () {
      if (sInput.value.trim().toLowerCase() !== q) return;
      var words = q.split(/\s+/).filter(Boolean);
      var res = [];
      for (var i = 0; i < prepared.length; i++) {
        var p = prepared[i], ok = true;
        for (var j = 0; j < words.length; j++) if (p.hay.indexOf(words[j]) < 0) { ok = false; break; }
        if (!ok) continue;
        var score = 0;
        if (p.lab.indexOf(q) >= 0) score += 10;
        if (p.hay.indexOf(q) >= 0) score += 3;
        words.forEach(function (w) { if (p.lab.indexOf(w) >= 0) score += 2; });
        res.push([score, i]);
      }
      res.sort(function (a, b) { return b[0] - a[0] || a[1] - b[1]; });
      var total = res.length;
      res = res.slice(0, 80);
      if (!total) { sBox.innerHTML = '<div class="rinfo">No matches for “' + escH(q) + '”</div>'; sBox.hidden = false; return; }
      var html = '<div class="rinfo">' + total + ' match' + (total === 1 ? '' : 'es') + (total > 80 ? ' — showing top 80' : '') + '</div>';
      res.forEach(function (r) {
        var p = prepared[r[1]], e = p.e, f = p.f;
        var syl = f[4] === 'syllabus' || f[4] === 'questions';
        var anchor = e[1] ? (f[4] === 'pdf' ? '#p' : syl ? '#' : '#s') + e[1] : '';
        var where = e[1] ? (f[4] === 'questions' ? e[2] : syl ? 'Syllabus statement ' + e[1] : (f[4] === 'pdf' ? 'Page ' : 'Slide ') + e[1] + (e[2] ? ' — ' + e[2] : '')) : (f[3] || '');
        var href = ROOT + 'p/' + f[0] + '.html?q=' + encodeURIComponent(q) + anchor;
        html += '<a class="r s-' + f[2] + '" href="' + href + '"><div class="rti"><span class="tag">' + SUBJ[f[2]] + '</span>' + escH(f[1]) + '</div>' +
          '<div class="rw">' + escH(where) + '</div><div class="rs">' + snippet(e[3] || e[2] || '', words) + '</div></a>';
      });
      sBox.innerHTML = html;
      sBox.hidden = false;
    });
  }
  if (sInput) {
    var tmr;
    sInput.addEventListener('input', function () { clearTimeout(tmr); tmr = setTimeout(runSearch, 120); });
    sInput.addEventListener('focus', function () { loadIndex(function () {}); if (sBox.innerHTML) sBox.hidden = false; });
    sInput.addEventListener('keydown', function (e) {
      var items = $$('.r', sBox);
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        selIdx = Math.max(0, Math.min(items.length - 1, selIdx + (e.key === 'ArrowDown' ? 1 : -1)));
        items.forEach(function (it, i) { it.classList.toggle('sel', i === selIdx); });
        if (items[selIdx]) items[selIdx].scrollIntoView({ block: 'nearest' });
      } else if (e.key === 'Enter') {
        var t = items[selIdx >= 0 ? selIdx : 0];
        if (t) location.href = t.href;
      } else if (e.key === 'Escape') { sBox.hidden = true; sInput.blur(); }
    });
    document.addEventListener('click', function (e) { if (!e.target.closest('.search')) sBox.hidden = true; });
  }

  /* ---------- highlight search term when arriving from search ---------- */
  var params = new URLSearchParams(location.search);
  var hq = (params.get('q') || '').trim();
  if (hq) {
    var target = location.hash ? document.getElementById(location.hash.slice(1)) : $('.main');
    var words = hq.toLowerCase().split(/\s+/).filter(function (w) { return w.length > 1; });
    var scope = target || $('.main');
    if (scope && words.length) {
      var re = new RegExp('(' + words.map(function (w) { return w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }).join('|') + ')', 'gi');
      var walker = document.createTreeWalker(scope, NodeFilter.SHOW_TEXT, null);
      var nodes = [], n;
      while ((n = walker.nextNode())) { if (n.parentNode.closest('math, script, .toc')) continue; if (re.test(n.nodeValue)) nodes.push(n); re.lastIndex = 0; }
      var first = null;
      nodes.forEach(function (node) {
        var frag = document.createDocumentFragment(), s = node.nodeValue, last = 0, m;
        re.lastIndex = 0;
        while ((m = re.exec(s))) {
          frag.appendChild(document.createTextNode(s.slice(last, m.index)));
          var mk = document.createElement('mark'); mk.className = 'hit'; mk.textContent = m[0];
          frag.appendChild(mk); if (!first) first = mk;
          last = m.index + m[0].length;
        }
        frag.appendChild(document.createTextNode(s.slice(last)));
        node.parentNode.replaceChild(frag, node);
      });
      setTimeout(function () {
        if (target && (target.tagName === 'SECTION' || target.classList.contains('stmt'))) { target.scrollIntoView(); target.classList.add('flash'); }
        else if (first) first.scrollIntoView({ block: 'center' });
      }, 50);
    }
  } else if (location.hash) {
    var t2 = document.getElementById(location.hash.slice(1));
    if (t2) setTimeout(function () { t2.scrollIntoView(); }, 30);
  }
})();
