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

  /* ---------- question bank: filter, command term, hide HL, show answers, random question ---------- */
  var qf = $('.qfilter');
  if (qf) {
    var qEls = $$('.qbank .q'), qSt = $$('.qstmt'), qSub = $$('.qbank .subtopic'), qTop = $$('.qbank .topic');
    var qOf = qEls.map(function (el) { return el.closest('.qstmt'); });
    var qHay = qEls.map(function (el, i) { return (el.textContent + ' ' + $('.qsh', qOf[i]).textContent).toLowerCase(); });
    var qTerm = $('.qterm'), qHL = $('.qbar .hltog input'), qAns = $('.anstog input'), qCnt = $('.qbar .sylcount'), qNo = $('.qbank .sylnone');
    try { qHL.checked = localStorage.getItem('notes-nohl') === '1'; } catch (e) {}
    var applyQ = function () {
      var q = qf.value.trim().toLowerCase(), words = q.split(/\s+/).filter(Boolean), term = qTerm.value, noHL = qHL.checked, shown = 0;
      qEls.forEach(function (el, i) {
        var ok = !(noHL && qOf[i].classList.contains('hl')) && (!term || el.getAttribute('data-cmd') === term) &&
          words.every(function (w) { return qHay[i].indexOf(w) >= 0; });
        el.hidden = !ok;
        if (ok) shown++;
      });
      qSt.forEach(function (s) {
        s.hidden = (noHL && s.classList.contains('hl')) || (!!(q || term) && !s.querySelector('.q:not([hidden])'));
      });
      qSub.forEach(function (s) { s.hidden = !s.querySelector('.qstmt:not([hidden])'); });
      qTop.forEach(function (t) { t.hidden = !t.querySelector('.subtopic:not([hidden])'); });
      $$('.syltoc li').forEach(function (li) {
        var t = document.getElementById(li.firstElementChild.getAttribute('href').slice(1));
        li.hidden = !!(t && t.hidden);
      });
      qCnt.textContent = (q || term || noHL ? shown + ' of ' : '') + qEls.length + ' questions';
      qNo.hidden = shown > 0;
    };
    qf.addEventListener('input', applyQ);
    qTerm.addEventListener('change', applyQ);
    qHL.addEventListener('change', function () {
      try { localStorage.setItem('notes-nohl', qHL.checked ? '1' : '0'); } catch (e) {}
      applyQ();
    });
    qAns.addEventListener('change', function () {
      $$('.qbank details.ans').forEach(function (d) { d.open = qAns.checked; });
    });
    $('.qrand').addEventListener('click', function () {
      var vis = qEls.filter(function (el) { return !el.hidden; });
      if (!vis.length) return;
      var el = vis[Math.floor(Math.random() * vis.length)];
      var d = $('details.ans', el);
      if (d) d.open = false;
      el.scrollIntoView({ block: 'center' });
      el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash');
      history.replaceState(null, '', '#' + el.id);
    });
    applyQ();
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
