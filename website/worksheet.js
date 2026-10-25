/* TAG Cypher - the Preview: the Secret Code on a background picture, with an answer line under every letter.
   Mirror of the desktop app's preview.py / worksheet.py. The pages built here ARE what the browser prints
   (@media print shows only them), so the preview and the print cannot drift.
   Layout maths comes from print_layout.js, the same rules the app uses (tests/vectors.json).
   app.js owns the font, colour, background and orientation controls and hands them over with update(). */
var TAGWorksheet = (function () {
  'use strict';
  var KEY = 'tagcypher-ws';
  var DEFAULTS = { add_lines: true, include_plain: false, include_note: false, scale: 100, top: 25, bottom: 25, left: 25, right: 25, page: 'letter' };
  var MM_PX = 96 / 25.4;

  function $(id) { return document.getElementById(id); }
  function load() { try { var o = JSON.parse(localStorage.getItem(KEY) || '{}') || {}; return { cur: o.cur || {}, presets: o.presets || {}, last: o.last || '' }; } catch (e) { return { cur: {}, presets: {}, last: '' }; } }
  var store = load();
  function save() { try { localStorage.setItem(KEY, JSON.stringify(store)); } catch (e) {} }

  var data = { code: '', plain: '', keyLine: '', note: '', hasNote: false };
  var style = { family: 'Consolas', color: '#3b1f0a', bg: null, landscape: false };
  var scanUrl = '', timer = 0, ratioCache = {};

  // advance width and capital height of the letter font, per em (measured from the real font, like the app does)
  function ratios() {
    var fam = style.family;
    if (ratioCache[fam]) return ratioCache[fam];
    var wr = 0.6, cr = 0.7;
    try {
      var ctx = document.createElement('canvas').getContext('2d');
      ctx.font = '1000px "' + fam + '", monospace';
      var w = ctx.measureText('M').width / 1000; if (w > 0.3 && w < 1.2) wr = w;
      var a = ctx.measureText('H').actualBoundingBoxAscent / 1000; if (a > 0.3 && a < 1) cr = a;
    } catch (e) {}
    ratioCache[fam] = [wr, cr];
    return ratioCache[fam];
  }

  function params() {
    return {
      add_lines: $('wsLines').checked, include_plain: $('wsPlain').checked, include_note: $('wsNote').checked && data.hasNote, scale: +$('wsScaleNum').value || 100,
      top: +$('wsTop').value || 0, bottom: +$('wsBottom').value || 0, left: +$('wsLeft').value || 0, right: +$('wsRight').value || 0,
      page: $('wsPage').value, landscape: !!style.landscape
    };
  }
  function setParams(p) {
    $('wsLines').checked = !!p.add_lines; $('wsPlain').checked = !!p.include_plain;
    $('wsNote').checked = !!p.include_note && data.hasNote; $('wsNote').disabled = !data.hasNote;
    $('wsNoteLbl').title = data.hasNote ? 'Print your Personal Note centered at the bottom of the page (inside the margins)' : 'Type something in the Personal Note box first';
    setScale(p.scale, true);
    $('wsTop').value = p.top; $('wsBottom').value = p.bottom; $('wsLeft').value = p.left; $('wsRight').value = p.right;
    $('wsPage').value = p.page;
  }
  function setScale(v, quiet) {
    v = Math.max(50, Math.min(200, Math.round(+v || 100)));
    $('wsScale').value = v; $('wsScaleNum').value = v;
    if (!quiet) changed();
  }
  function changed() {
    store.cur = params(); save();
    clearTimeout(timer); timer = setTimeout(render, 60);
  }

  function el(tag, cls, css) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (css) e.style.cssText = css;
    return e;
  }
  function mm(v) { return v + 'mm'; }

  // key line only (two lines: the key, then the explanation); measured in a hidden copy so pagination knows how much room page 1 has
  function makeHeader(pw) {
    var h = el('div', 'ws-head', 'width:' + mm(pw));
    var k = el('div', 'ws-key'); k.textContent = data.keyLine.replace(' (', '\n(');
    h.appendChild(k);
    return h;
  }
  function setVars(node, m, p) {
    node.style.setProperty('--em', mm(m.em)); node.style.setProperty('--cw', mm(m.cell_w));
    node.style.setProperty('--code-h', mm(m.code_h)); node.style.setProperty('--write-h', mm(m.write_h));
    node.style.setProperty('--tick', mm(Math.min(m.write_h * 0.35, 1.6)));
    node.style.setProperty('--line-w', mm(Math.max(0.2, 0.3 * p.scale / 100)));
    node.style.setProperty('--ink', style.color);
    node.style.setProperty('--font', '"' + style.family + '", monospace');
  }

  // the @page rule makes the browser's own print (Print button or Ctrl+P) use the paper size and orientation shown here
  function pageStyle(p) {
    var st = $('pageStyle');
    if (!st) { st = document.createElement('style'); st.id = 'pageStyle'; document.head.appendChild(st); }
    st.textContent = '@page { size: ' + (p.page === 'a4' ? 'A4' : 'letter') + ' ' + (p.landscape ? 'landscape' : 'portrait') + '; margin: 0; }';
  }

  function render() {
    if ($('preview').hidden) return;
    var p = params(), rr = ratios(), wr = rr[0], cr = rr[1];
    var m = TagLayout.metrics(p.scale, wr, cr);
    var pr = TagLayout.printable(p.page, p.landscape, p.top, p.bottom, p.left, p.right), pw = pr[0];
    var sz = TagLayout.pageSize(p.page, p.landscape);
    pageStyle(p);

    var host = $('wsPages'); host.innerHTML = '';
    var probe = el('div', 'ws-page ws-probe'); setVars(probe, m, p);
    probe.style.cssText += ';position:absolute;visibility:hidden;left:-9999px;top:0;width:' + mm(pw);
    var hd = makeHeader(pw); probe.appendChild(hd); host.appendChild(probe);
    var headerH = hd.getBoundingClientRect().height / MM_PX;
    var noteH = 0, z = p.scale / 100;
    if (p.include_note) {                                   // the Personal Note: centred at the bottom of the last page
      var pn = el('div', 'ws-note ws-probe-note'); pn.innerHTML = '<div class="ws-note-in">' + data.note + '</div>'; pn.style.cssText += ';zoom:' + z + ';width:' + mm(pw / z);
      probe.appendChild(pn);
      noteH = pn.getBoundingClientRect().height / MM_PX;
    }
    host.removeChild(probe);
    var footerH = p.include_note ? noteH + m.code_h * 0.5 : 0;

    var lay = TagLayout.build(data.code, data.plain, p.include_plain, p.add_lines, p.scale, wr, cr, p.page, p.landscape,
                              p.top, p.bottom, p.left, p.right, headerH, footerH);
    lay.pages.forEach(function (idxs, pi) {
      var page = el('section', 'ws-page', 'width:' + mm(sz[0]) + ';height:' + mm(sz[1]));
      setVars(page, m, p);
      if (style.bg) {                                    // the background picture (printed); turned on its side for landscape
        var bg = el('img', 'ws-bg'); bg.src = style.bg.file; bg.alt = '';
        if (p.landscape) bg.style.cssText = 'width:' + mm(sz[1]) + ';height:' + mm(sz[0]) + ';left:50%;top:50%;transform:translate(-50%,-50%) rotate(90deg)';
        page.appendChild(bg);
      }
      if (scanUrl) { var sc = el('img', 'ws-scan'); sc.src = scanUrl; sc.alt = ''; page.appendChild(sc); }   // preview only: never printed
      var box = el('div', 'ws-content', 'left:' + mm(p.left) + ';top:' + mm(p.top) + ';width:' + mm(pw));
      if (pi === 0) { box.appendChild(makeHeader(pw)); box.appendChild(el('div', 'ws-gap', 'height:' + mm(m.code_h * 0.5))); }
      idxs.forEach(function (ri) {
        var row = lay.rows[ri];
        var rowEl = el('div', 'ws-row ' + row.kind + (row.cont ? ' cont' : ''), 'height:' + mm(lay.heights[ri]));
        TagLayout.cells(row.text, p.add_lines && row.kind === 'code').forEach(function (c) {
          var cell = el('div', 'c');
          var ch = el('span', 'ch'); ch.textContent = c[0];
          cell.appendChild(ch);
          if (row.kind === 'code' && p.add_lines) cell.appendChild(el('i', 'ans' + (c[1] ? ' ln' : '')));
          rowEl.appendChild(cell);
        });
        box.appendChild(rowEl);
      });
      page.appendChild(box);
      if (p.include_note && pi === lay.pages.length - 1) {
        var nt = el('div', 'ws-note', 'zoom:' + z + ';left:' + mm(p.left / z) + ';bottom:' + mm(p.bottom / z) + ';width:' + mm(pw / z));
        nt.innerHTML = '<div class="ws-note-in">' + data.note + '</div>';
        page.appendChild(nt);
      }
      host.appendChild(page);
    });
    fitStage(sz);
    $('wsInfo').textContent = lay.pages.length + (lay.pages.length === 1 ? ' page' : ' pages') + ' · ' + lay.cols + ' letters per row';
  }

  // on screen the pages are shrunk to fit the panel; printing ignores this (see style.css)
  function fitStage(sz) {
    var stage = $('wsStage'), host = $('wsPages'), scaler = $('wsScaler');
    var pages = host.children.length;
    var avail = stage.clientWidth - 24;
    var s = Math.max(0.2, Math.min(1.4, avail / (sz[0] * MM_PX)));
    host.style.transform = 'scale(' + s + ')';
    var pagePx = sz[1] * MM_PX, gap = 14;
    scaler.style.width = (sz[0] * MM_PX * s) + 'px';
    scaler.style.height = ((pagePx * pages + gap * (pages - 1)) * s) + 'px';
  }

  function fit() {
    var p = params(), r = ratios();
    var pr = TagLayout.printable(p.page, p.landscape, p.top, p.bottom, p.left, p.right);
    setScale(TagLayout.fitScale(TagLayout.longestLine(data.code), pr[0], TagLayout.metrics(100, r[0], r[1]).cell_w));
  }

  function refreshPresets(select) {
    var sel = $('wsPreset'); sel.innerHTML = '';
    var o0 = document.createElement('option'); o0.value = ''; o0.textContent = '(my settings)'; sel.appendChild(o0);
    Object.keys(store.presets).sort().forEach(function (n) {
      var o = document.createElement('option'); o.value = n; o.textContent = n; sel.appendChild(o);
    });
    sel.value = store.presets[select] ? select : '';
  }

  function open(d, st) {
    data = d;
    if (st) style = Object.assign(style, st);
    setParams(Object.assign({}, DEFAULTS, store.cur));
    refreshPresets(store.last);
    $('preview').hidden = false;
    document.body.classList.add('ws-open');
    render();
    $('printBtn').focus();
  }
  function close() { $('preview').hidden = true; document.body.classList.remove('ws-open'); }
  // app.js calls this when the font, colour, background or orientation changes
  function update(st) { style = Object.assign(style, st); if (!$('preview').hidden) { clearTimeout(timer); timer = setTimeout(render, 30); } }
  function print() { pageStyle(params()); window.print(); }

  function init() {
    ['wsTop', 'wsBottom', 'wsLeft', 'wsRight', 'wsPage', 'wsLines', 'wsPlain', 'wsNote'].forEach(function (id) { $(id).addEventListener('input', changed); $(id).addEventListener('change', changed); });
    $('wsScale').addEventListener('input', function () { setScale(this.value); });
    $('wsScaleNum').addEventListener('input', function () { if (this.value !== '') setScale(this.value); });
    $('wsScaleNum').addEventListener('change', function () { setScale(this.value); });
    $('wsFit').addEventListener('click', fit);
    $('wsPreset').addEventListener('change', function () {
      var n = this.value; store.last = n; save();
      var pr = store.presets[n]; if (!pr) return;
      $('wsTop').value = pr.top; $('wsBottom').value = pr.bottom; $('wsLeft').value = pr.left; $('wsRight').value = pr.right;
      setScale(pr.scale);
    });
    $('wsSave').addEventListener('click', function () {
      var n = (window.prompt('Name for these settings (for example Space paper):') || '').trim();
      if (!n) return;
      var p = params();
      store.presets[n] = { scale: p.scale, top: p.top, bottom: p.bottom, left: p.left, right: p.right };
      store.last = n; save(); refreshPresets(n);
    });
    $('wsDel').addEventListener('click', function () {
      var n = $('wsPreset').value;
      if (!n) return;
      delete store.presets[n]; store.last = ''; save(); refreshPresets('');
    });
    $('wsBgBtn').addEventListener('click', function () { $('wsBgFile').click(); });
    $('wsBgFile').addEventListener('change', function () {
      var f = this.files && this.files[0]; if (!f) return;
      if (scanUrl) URL.revokeObjectURL(scanUrl);
      scanUrl = URL.createObjectURL(f); this.value = ''; render();
    });
    $('wsBgClear').addEventListener('click', function () { if (scanUrl) URL.revokeObjectURL(scanUrl); scanUrl = ''; render(); });
    window.addEventListener('resize', function () { if (!$('preview').hidden) render(); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();

  return { open: open, close: close, update: update, print: print };
})();
