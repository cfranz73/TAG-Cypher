/* TAG Cypher - pure layout maths for the answer-line worksheet (mirror of print_layout.py, line for line).
   No DOM access here, so it runs in a browser, in QJSEngine (pytest) and in Node. All lengths are millimetres. */
var TagLayout = (function () {
  'use strict';
  var TAB_WIDTH = 4;
  var PAGES = { letter: [215.9, 279.4], a4: [210.0, 297.0] };
  var MIN_SCALE = 50, MAX_SCALE = 200, BASE_PT = 16.0, PT_MM = 0.352778, CODE_ROW_EM = 1.25, WRITE_ROW_CAP = 1.6, ROW_GAP_EM = 0.3, CELL_PAD = 1.15, EPS = 1e-9;

  function r4(x) { return Math.round(x * 10000) / 10000; }
  function chars(s) { return Array.from(s); }

  function normalize(text) {
    return text.replace(/\r\n/g, '\n').replace(/\r/g, '\n').replace(/\t/g, new Array(TAB_WIDTH + 1).join(' '));
  }
  function isLetter(ch) { return (ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z'); }

  function splitRows(text, cols, kind) {
    kind = kind || 'code';
    cols = Math.max(1, Math.floor(cols));
    var rows = [];
    normalize(text).split('\n').forEach(function (line, li) {
      var cs = chars(line);
      if (!cs.length) { rows.push({ line: li, cont: false, text: '', kind: kind }); return; }
      for (var k = 0; k < cs.length; k += cols) rows.push({ line: li, cont: k > 0, text: cs.slice(k, k + cols).join(''), kind: kind });
    });
    return rows;
  }
  function cells(rowText, addLines) {
    return chars(rowText).map(function (ch) { return [ch, !!addLines && isLetter(ch)]; });
  }
  function longestLine(text) {
    return Math.max.apply(null, [0].concat(normalize(text).split('\n').map(function (l) { return chars(l).length; })));
  }
  function metrics(scale, widthRatio, capRatio, basePt) {
    var em = (basePt === undefined ? BASE_PT : basePt) * PT_MM * scale / 100.0;
    var cap = em * capRatio, codeH = em * CODE_ROW_EM, writeH = Math.max(cap * WRITE_ROW_CAP, cap * 1.3);
    var gapH = em * ROW_GAP_EM;
    return { em: r4(em), cell_w: r4(em * widthRatio * CELL_PAD), cap_h: r4(cap), code_h: r4(codeH), write_h: r4(writeH), gap_h: r4(gapH), pair_h: r4(codeH + writeH + gapH) };
  }
  function pageSize(page, landscape) {
    var p = PAGES[page] || PAGES.letter;
    return landscape ? [p[1], p[0]] : [p[0], p[1]];
  }
  function printable(page, landscape, top, bottom, left, right) {
    var s = pageSize(page, landscape);
    return [r4(Math.max(10.0, s[0] - left - right)), r4(Math.max(10.0, s[1] - top - bottom))];
  }
  function colsFor(printableW, cellW) { return Math.max(1, Math.floor(printableW / cellW + EPS)); }
  function fitScale(maxChars, printableW, cellWAt100) {
    if (maxChars <= 0 || cellWAt100 <= 0) return 100;
    var best = MIN_SCALE;
    for (var s = MIN_SCALE; s <= MAX_SCALE; s++) if (maxChars * cellWAt100 * s / 100.0 <= printableW + EPS) best = s;
    return best;
  }
  function paginate(heights, firstAvail, avail) {
    var pages = [], cur = [], used = 0.0, room = firstAvail;
    heights.forEach(function (h, i) {
      if (cur.length && used + h > room + EPS) { pages.push(cur); cur = []; used = 0.0; room = avail; }
      cur.push(i); used += h;
    });
    pages.push(cur);
    return pages;
  }
  function build(code, plain, includePlain, addLines, scale, widthRatio, capRatio, page, landscape, top, bottom, left, right, headerH, footerH) {
    footerH = footerH || 0;
    var m = metrics(scale, widthRatio, capRatio);
    var p = printable(page, landscape, top, bottom, left, right), pw = p[0], ph = p[1];
    var cols = colsFor(pw, m.cell_w);
    var rows = splitRows(code, cols, 'code');
    if (includePlain && plain.trim()) {
      rows.push({ line: -1, cont: false, text: 'My message:', kind: 'label' });
      rows = rows.concat(splitRows(plain, cols, 'plain'));
    }
    var heights = rows.map(function (r) { return (r.kind === 'code' && addLines) ? m.pair_h : m.code_h; });
    var gap = m.code_h * 0.5;
    var pages = paginate(heights, Math.max(0.0, ph - headerH - gap), ph);
    if (footerH > 0) {
      var last = pages[pages.length - 1], used = pages.length === 1 ? headerH + gap : 0.0;
      last.forEach(function (i) { used += heights[i]; });
      if (used + footerH > ph + EPS) pages.push([]);
    }
    return { metrics: m, cols: cols, printable_w: pw, printable_h: ph, rows: rows, heights: heights.map(r4), pages: pages };
  }
  return { TAB_WIDTH: TAB_WIDTH, normalize: normalize, isLetter: isLetter, splitRows: splitRows, cells: cells, longestLine: longestLine,
           metrics: metrics, pageSize: pageSize, printable: printable, colsFor: colsFor, fitScale: fitScale, paginate: paginate, build: build, r4: r4 };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = TagLayout;
