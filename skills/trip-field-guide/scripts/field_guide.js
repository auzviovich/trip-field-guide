(function () {
  var LS = document.body.dataset.ls || 'trip-';
  function get(k) { try { return JSON.parse(localStorage.getItem(LS + k) || '{}'); } catch (e) { return {}; } }
  function set(k, v) { try { localStorage.setItem(LS + k, JSON.stringify(v)); } catch (e) {} }
  var $$ = function (s, r) { return Array.prototype.slice.call((r || document).querySelectorAll(s)); };

  // ---- views (tabs) ----
  var views = $$('.view'), tabs = $$('.tabs a'), nav = document.querySelector('.tabs');
  function syncTabsFade() { if (nav) nav.classList.toggle('more-r', nav.scrollWidth - nav.clientWidth - nav.scrollLeft > 6); }
  if (nav) { nav.addEventListener('scroll', syncTabsFade, { passive: true }); window.addEventListener('resize', syncTabsFade); syncTabsFade(); }
  function show(name, keepScroll) {
    if (!document.getElementById(name)) name = 'plan';
    views.forEach(function (v) { v.classList.toggle('on', v.id === name); });
    tabs.forEach(function (t) { t.classList.toggle('on', t.dataset.view === name); if (t.dataset.view === name && t.scrollIntoView) t.scrollIntoView({ block: 'nearest', inline: 'center' }); });
    try { history.replaceState(null, '', '#' + name); } catch (e) {}
    syncSw(); syncTabsFade();
    if (!keepScroll) window.scrollTo(0, 0);
  }
  function selectCity(i) {
    $$('.city').forEach(function (c) { c.classList.toggle('on', c.dataset.city === String(i)); });
    $$('[data-citytab]').forEach(function (b) { b.classList.toggle('on', b.dataset.citytab === String(i)); });
    set('city-' + leg, { i: i });
  }
  var leg = 'main', sw = document.getElementById('legsw');
  function syncSw() { var cur = document.querySelector('.view.on'); if (sw) sw.hidden = !(cur && cur.querySelector('[data-leg]')); }
  function setLeg(l) {
    if (!sw || !document.querySelector('[data-legbtn="' + l + '"]')) l = 'main';
    leg = l; document.body.dataset.leg = l; set('leg', { l: l });
    $$('[data-legbtn]').forEach(function (x) { x.classList.toggle('on', x.dataset.legbtn === l); });
    var cur = document.querySelector('.view.on'), tab = cur && document.querySelector('.tabs a[data-view="' + cur.id + '"]');
    if (tab && tab.dataset.leg && tab.dataset.leg !== l) show('plan');
    if (typeof apply === 'function') { pf = 'must'; apply(); }
    var saved = get('city-' + l).i, first = document.querySelector('[data-citytab][data-leg="' + l + '"]');
    selectCity(saved != null && document.querySelector('[data-citytab="' + saved + '"][data-leg="' + l + '"]') ? saved : (first ? first.dataset.citytab : 0));
  }
  $$('[data-legbtn]').forEach(function (x) { x.addEventListener('click', function () { setLeg(x.dataset.legbtn); }); });
  function go(id) {
    var el = document.getElementById(id);
    if (!el) return show('plan');
    if (el.classList.contains('view')) return show(id);
    var lg = el.closest('[data-leg]'); if (lg && lg.dataset.leg !== leg) setLeg(lg.dataset.leg);
    var v = el.closest('.view'); if (v) show(v.id, true);
    if (el.classList.contains('city')) selectCity(el.dataset.city);
    if (el.tagName === 'DETAILS') el.open = true;
    setTimeout(function () { el.scrollIntoView({ block: 'start' }); }, 30);
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#"]');
    if (!a) return;
    e.preventDefault(); go(a.getAttribute('href').slice(1));
  });
  $$('[data-citytab]').forEach(function (b) { b.addEventListener('click', function () { selectCity(b.dataset.citytab); }); });

  // ---- countdown, today ----
  var b = document.body, start = new Date(b.dataset.start + 'T00:00:00'), end = new Date(b.dataset.end + 'T23:59:59');
  var now = new Date(), day = 86400000, el = document.getElementById('countdown');
  var iso = now.getFullYear() + '-' + String(now.getMonth() + 1).padStart(2, '0') + '-' + String(now.getDate()).padStart(2, '0');
  var todayCity = null;
  if (now < start) { var n = Math.ceil((start - now) / day); el.textContent = '· ' + n + (n === 1 ? ' day' : ' days') + (b.dataset.dest ? ' to ' + b.dataset.dest : ' to go'); }
  else if (now <= end) {
    el.textContent = '· day ' + (Math.floor((now - start) / day) + 1) + ' of ' + b.dataset.days;
    $$('[data-date="' + iso + '"]').forEach(function (x) { x.classList.add('today'); if (x.tagName === 'DETAILS') x.open = true; });
  }

  // ---- shortlist + place filter (per city) ----
  var stars = get('star'), went = get('went'), pf = 'must';
  function paint(card) {
    var on = !!stars[card.dataset.id], s = card.querySelector('.star');
    s.textContent = on ? '★' : '☆'; s.setAttribute('aria-pressed', on ? 'true' : 'false'); card.classList.toggle('starred', on);
  }
  function apply() {
    $$('.city').forEach(function (city) {
      var shown = 0;
      $$('.place', city).forEach(function (c) {
        var ok = pf === 'any' || (pf === 'must' ? c.dataset.pri === 'red' : pf === 'star' ? !!stars[c.dataset.id] : pf === 'went' ? !!went[c.dataset.id] : pf === 'food' ? c.dataset.cat === 'Food & Drink' : pf === 'sights' ? c.dataset.cat === 'History & Culture' : pf === 'bars' ? c.dataset.cat === 'Nightlife & Bars' : c.dataset.crew === pf);
        c.hidden = !ok; if (ok) shown++;
      });
      city.querySelector('.count').textContent = shown + (shown === 1 ? ' place' : ' places');
      city.querySelector('.empty').hidden = shown > 0;
    });
    $$('[data-pf]').forEach(function (x) { x.classList.toggle('on', x.dataset.pf === pf); });
  }
  $$('.place[data-id]').forEach(function (card) {
    paint(card);
    card.querySelector('.star').addEventListener('click', function () {
      if (stars[card.dataset.id]) delete stars[card.dataset.id]; else stars[card.dataset.id] = 1;
      set('star', stars); paint(card); if (pf === 'star') apply();
    });
  });
  $$('[data-pf]').forEach(function (btn) { btn.addEventListener('click', function () { pf = btn.dataset.pf; apply(); }); });
  apply();

  // ---- checklists ----
  var done = get('done');
  $$('.todo input').forEach(function (cb) {
    if (cb.dataset.k in done) cb.checked = done[cb.dataset.k];
    cb.closest('li').classList.toggle('done', cb.checked);
    cb.addEventListener('change', function () { done[cb.dataset.k] = cb.checked; set('done', done); cb.closest('li').classList.toggle('done', cb.checked); });
  });

  // ---- temperature unit ----
  function setUnit(u) {
    $$('.tmp').forEach(function (t) {
      var f = function (c) { return u === 'F' ? Math.round(c * 9 / 5 + 32) : c; }, c = +t.dataset.c, short = t.classList.contains('short');
      t.textContent = (t.dataset.lo != null ? f(+t.dataset.lo) + '–' : '') + f(c) + '°' + (short ? '' : u);
    });
    $$('[data-unit]').forEach(function (b) { b.classList.toggle('on', b.dataset.unit === u); });
    set('unit', { u: u });
  }
  $$('[data-unit]').forEach(function (b) { b.addEventListener('click', function () { setUnit(b.dataset.unit); }); });
  setUnit(get('unit').u || 'F');

  // ---- went here ----
  function wentList() {
    var ul = document.getElementById('went-list'); if (!ul) return;
    var names = Object.keys(went).map(function (k) { return went[k]; });
    ul.innerHTML = ''; names.forEach(function (n) { var li = document.createElement('li'), d = document.createElement('div'), b = document.createElement('b'); b.textContent = n; d.appendChild(b); li.appendChild(d); ul.appendChild(li); });
    document.getElementById('went-none').hidden = names.length > 0;
    document.getElementById('went-text').value = names.join('\n');
  }
  $$('.place[data-id] .went').forEach(function (btn) {
    var card = btn.closest('.place'), id = card.dataset.id;
    function p() { btn.setAttribute('aria-pressed', went[id] ? 'true' : 'false'); btn.textContent = went[id] ? '✓ Went' : 'Went here'; }
    p();
    btn.addEventListener('click', function () { if (went[id]) delete went[id]; else went[id] = btn.dataset.name + ' (' + btn.dataset.where + ')'; set('went', went); p(); wentList(); if (pf === 'went') apply(); });
  });
  wentList();

  // ---- copy helper ----
  function copyText(btn, txt) {
    if (!txt) return;
    var orig = btn.dataset.orig || btn.textContent; btn.dataset.orig = orig;
    var ok = function () { btn.textContent = 'Copied ✓'; clearTimeout(btn._t); btn._t = setTimeout(function () { btn.textContent = orig; }, 1800); };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(txt).then(ok, function () { fallbackCopy(txt, ok); });
    } else fallbackCopy(txt, ok);
  }
  function fallbackCopy(txt, doneCb) {
    var ta = document.createElement('textarea'); ta.value = txt; ta.setAttribute('readonly', ''); ta.style.cssText = 'position:fixed;opacity:0';
    document.body.appendChild(ta); ta.select(); try { document.execCommand('copy'); doneCb(); } catch (e) {} ta.remove();
  }
  $$('.copybtn[data-copy]').forEach(function (btn) { btn.addEventListener('click', function () { copyText(btn, btn.dataset.copy); }); });

  // ---- money: spend log & settle-up ----
  var fx = {}; try { fx = JSON.parse(b.dataset.fx || '{}'); } catch (e) {} fx.USD = 1;
  var SYM = { USD: '$', EUR: '€', GBP: '£', JPY: '¥', CNY: '¥', ILS: '₪', INR: '₹', KRW: '₩', THB: '฿', VND: '₫', PHP: '₱', TRY: '₺' };
  function fmt(v, c) { return (SYM[c] || '') + v.toLocaleString('en-US', { maximumFractionDigits: v < 20 ? 2 : 0 }) + (SYM[c] ? '' : ' ' + c); }
  var form = document.getElementById('spendform');
  if (form) {
    var people = JSON.parse(form.dataset.people || '[]'), sandbox = form.dataset.sandbox === '1';
    var seed = []; try { seed = JSON.parse(form.dataset.seed || '[]'); } catch (e) {}
    var savedSpend = get('spend'), hasSaved = Array.isArray(savedSpend.items);
    var items = (hasSaved ? savedSpend.items : (sandbox ? seed.slice() : [])).map(function (x, n) { x.id = x.id || 'l' + (x.at || n); return x; });
    var col = null, statusEl = document.getElementById('sp-status'), dateEl = document.getElementById('sp-date'), copyBtn = document.getElementById('sp-copy'), resetBtn = document.getElementById('sp-reset');
    var defaultDate = form.dataset.defaultDate || iso;
    if (dateEl) dateEl.value = defaultDate;
    var lastOwesText = '';
    var clean = function (x, id) {
      var cur = fx[x.cur] ? x.cur : 'USD', split = Array.isArray(x.split) ? x.split.filter(function (n) { return people.indexOf(n) >= 0; }) : [];
      return { id: id, what: String(x.what || '').slice(0, 200), amt: +x.amt || 0, cur: cur, who: people.indexOf(x.who) >= 0 ? x.who : people[0], split: split.length ? split : people.slice(), date: String(x.date || '').slice(0, 10), at: +x.at || 0 };
    };
    var row = function (ul, title, sub, right, onDel) {
      var li = document.createElement('li'), d = document.createElement('div'), bb = document.createElement('b'), sm = document.createElement('small'), sp = document.createElement('span');
      bb.textContent = title; sm.textContent = sub; d.appendChild(bb); d.appendChild(sm); sp.className = 'mono'; sp.textContent = right;
      if (onDel) {
        var x = document.createElement('button'); x.type = 'button'; x.textContent = '×'; x.setAttribute('aria-label', 'Remove ' + title);
        x.addEventListener('click', function () {
          if (!x.classList.contains('arm')) {
            x.classList.add('arm'); x.textContent = 'Delete?';
            clearTimeout(x._t); x._t = setTimeout(function () { x.classList.remove('arm'); x.textContent = '×'; }, 3000);
            return;
          }
          clearTimeout(x._t); onDel();
        });
        sp.appendChild(x);
      }
      li.appendChild(d); li.appendChild(sp); ul.appendChild(li);
    };
    var drawSpend = function () {
      var ul = document.getElementById('sp-list'), tot = 0, lines = [], paid = {}, share = {};
      people.forEach(function (n) { paid[n] = 0; share[n] = 0; });
      ul.innerHTML = '';
      items.map(function (x) { return clean(x, x.id); }).forEach(function (it) {
        var u = it.amt * (fx[it.cur] || 0); tot += u; paid[it.who] += u; it.split.forEach(function (n) { share[n] += u / it.split.length; });
        row(ul, it.what, it.who + ' paid · for ' + (it.split.length === people.length ? 'everyone' : it.split.join(', ')) + (it.date ? ' · ' + it.date.slice(5) : ''), fmt(it.amt, it.cur) + (it.cur === 'USD' ? '' : ' ≈ $' + u.toFixed(0)), function () {
          if (col) col.doc(it.id).delete().catch(function () {}); else { items = items.filter(function (x) { return x.id !== it.id; }); set('spend', { items: items }); drawSpend(); }
        });
        lines.push([it.date, it.what, it.amt + ' ' + it.cur, '$' + u.toFixed(2), 'paid by ' + it.who, 'for ' + it.split.join('+')].join(' | '));
      });
      // balances and the fewest payments that settle them
      var net = people.map(function (n) { return { n: n, c: Math.round((paid[n] - share[n]) * 100) }; });
      var bal = document.getElementById('sp-bal'); bal.innerHTML = '';
      net.forEach(function (p) { var d = document.createElement('div'), b1 = document.createElement('b'), s1 = document.createElement('span'); b1.textContent = p.n; s1.textContent = 'paid $' + paid[p.n].toFixed(0) + ' · ' + (p.c === 0 ? 'even' : (p.c > 0 ? 'is owed $' : 'owes $') + (Math.abs(p.c) / 100).toFixed(0)); d.className = p.c > 0 ? 'pos' : p.c < 0 ? 'neg' : ''; d.appendChild(b1); d.appendChild(s1); bal.appendChild(d); });
      var owes = document.getElementById('sp-owes'); owes.innerHTML = '';
      var deb = net.filter(function (p) { return p.c < 0; }).map(function (p) { return { n: p.n, c: -p.c }; }).sort(function (a, z) { return z.c - a.c; });
      var cre = net.filter(function (p) { return p.c > 0; }).map(function (p) { return { n: p.n, c: p.c }; }).sort(function (a, z) { return z.c - a.c; });
      var a = 0, z = 0, owesLines = [];
      while (a < deb.length && z < cre.length) {
        var m = Math.min(deb[a].c, cre[z].c);
        if (m >= 50) {
          var amtStr = '$' + (m / 100).toFixed(2);
          var pr = document.createElement('p'), b2 = document.createElement('b'); b2.textContent = amtStr; pr.appendChild(document.createTextNode(deb[a].n + ' pays ' + cre[z].n + ' ')); pr.appendChild(b2); owes.appendChild(pr);
          owesLines.push(deb[a].n + ' -> ' + cre[z].n + ': ' + amtStr);
        }
        deb[a].c -= m; cre[z].c -= m; if (!deb[a].c) a++; if (!cre[z].c) z++;
      }
      lastOwesText = owesLines.join('\n');
      if (copyBtn) copyBtn.hidden = !owesLines.length;
      if (!owesLines.length) { var e0 = document.createElement('p'); e0.className = 'muted'; e0.textContent = items.length ? 'All square.' : 'No shared costs yet.'; owes.appendChild(e0); }
      document.getElementById('sp-total').textContent = items.length ? items.length + (items.length === 1 ? ' cost' : ' costs') + ', about $' + tot.toFixed(0) + ' in all' : '';
      document.getElementById('sp-text').value = lines.join('\n');
    };
    if (copyBtn) copyBtn.addEventListener('click', function () { copyText(copyBtn, lastOwesText); });
    if (resetBtn) resetBtn.addEventListener('click', function () { items = seed.slice().map(function (x, n) { return Object.assign({}, x, { id: x.id || 's' + n }); }); set('spend', { items: items }); drawSpend(); });
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      var am = parseFloat(document.getElementById('sp-amt').value), w = document.getElementById('sp-what').value.trim(); if (!am || !w) return;
      var split = $$('input[name="sp-split"]', form).filter(function (c) { return c.checked; }).map(function (c) { return c.value; }); if (!split.length) return;
      var it = { amt: am, cur: document.getElementById('sp-cur').value, what: w, who: (form.querySelector('input[name="sp-who"]:checked') || {}).value || people[0], split: split, at: Date.now(),
        date: (dateEl && dateEl.value) ? dateEl.value.slice(0, 10) : defaultDate };
      document.getElementById('sp-amt').value = ''; document.getElementById('sp-what').value = '';
      if (col) col.add(it).catch(function () { statusEl.textContent = 'Could not save that.'; });
      else { it.id = 'l' + it.at; items.push(it); set('spend', { items: items }); drawSpend(); }
    });
    statusEl.textContent = sandbox ? 'Interactive sandbox: add or remove a cost to test the math. Changes stay in your browser (on a real trip they sync across phones).' : 'Saved on this device.';
    drawSpend();
    if (!sandbox && window.claude && window.claude.use) window.claude.use('db').then(function (db) {
      if (!db) return;
      var local = items.slice(); col = db.collection('expenses');
      col.orderBy('at').onSnapshot(function (snap) {
        items = snap.docs.map(function (d) { var x = d.data() || {}; return clean(x, d.id); });
        statusEl.textContent = 'Live: synced across your devices.'; drawSpend();
      }, function () { statusEl.textContent = 'Sync stopped. Reload to reconnect.'; });
      if (local.length) { set('spend', { items: [] }); local.reduce(function (pr, x) { var y = clean(x, ''); delete y.id; return pr.then(function () { return col.add(y); }); }, Promise.resolve()).catch(function () {}); }
    }, function () {});
  }

  // ---- suggestions (shared; needs the page's database) ----
  var sg = document.getElementById('sugg');
  if (sg && window.claude && window.claude.use) Promise.all([window.claude.use('db'), window.claude.use('user')]).then(function (r) {
    var db = r[0], user = r[1]; if (!db) return;
    var scol = db.collection('suggestions'), f = document.getElementById('sugg-form'), inp = document.getElementById('sugg-text'), note = document.getElementById('sugg-note'), LBL = { added: 'added', declined: 'not this time' };
    sg.hidden = false;
    if (user) user.can('data.write').then(function (ok) { if (ok === false) { f.hidden = true; note.textContent = 'Ask ' + (sg.dataset.owner || 'the trip owner') + ' for Contributor access to add ideas here.'; } }, function () {});
    scol.orderBy('at').onSnapshot(function (snap) {
      var rows = snap.docs.map(function (d) { return d.data() || {}; }), ids = rows.map(function (x) { return x.by; }).filter(Boolean);
      (user && ids.length ? user.profiles(ids) : Promise.resolve({})).then(function (ps) {
        var ul = document.getElementById('sugg-list'); ul.innerHTML = '';
        rows.forEach(function (x) {
          var li = document.createElement('li'), d = document.createElement('div'), b1 = document.createElement('b'), sm = document.createElement('small');
          b1.textContent = String(x.text || ''); sm.textContent = ((ps && ps[x.by] && ps[x.by].name) || 'Someone') + ' · ' + (LBL[x.status] || 'new') + (x.reply ? ' · ' + x.reply : '');
          d.appendChild(b1); d.appendChild(sm); li.appendChild(d); ul.appendChild(li);
        });
      }, function () {});
    }, function () {});
    f.addEventListener('submit', function (e) {
      e.preventDefault(); var t = inp.value.trim(); if (!t) return;
      (user ? user.id() : Promise.resolve(null)).then(function (id) { return scol.add({ walk: '', leg: leg, text: t, by: id || null, at: Date.now(), status: 'new' }); })
        .then(function () { inp.value = ''; }, function () { note.textContent = 'Could not save that. You may only have view access.'; });
    });
  }, function () {});

  // ---- documents: tap a pass to fill the screen, tap again to zoom ----
  $$('.docimg').forEach(function (b) {
    b.addEventListener('click', function () {
      var box = document.createElement('div'), im = document.createElement('img'), x = document.createElement('button');
      box.className = 'lightbox'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', b.getAttribute('aria-label') || 'Document');
      im.src = b.querySelector('img').src; im.alt = b.querySelector('img').alt; x.type = 'button'; x.textContent = 'Close';
      function close() { document.removeEventListener('keydown', key); box.remove(); b.focus(); }
      function key(e) { if (e.key === 'Escape') close(); }
      im.addEventListener('click', function (e) {
        var fx = e.offsetX / im.clientWidth, fy = e.offsetY / im.clientHeight; e.stopPropagation(); box.classList.toggle('zoom');
        if (box.classList.contains('zoom')) { box.scrollLeft = im.clientWidth * fx - box.clientWidth / 2; box.scrollTop = im.clientHeight * fy - box.clientHeight / 2 + 56; }
      });
      x.addEventListener('click', close); box.addEventListener('click', close); document.addEventListener('keydown', key);
      box.appendChild(x); box.appendChild(im); document.body.appendChild(box); x.focus();
    });
  });

  // ---- initial state ----
  setLeg(get('leg').l || 'main');
  var h = (location.hash || '').slice(1);
  if (h) go(h); else show('plan', true);
  window.addEventListener('hashchange', function () { var x = (location.hash || '').slice(1); var cur = document.querySelector('.view.on'); if (x && (!cur || cur.id !== x)) go(x); });
})();
