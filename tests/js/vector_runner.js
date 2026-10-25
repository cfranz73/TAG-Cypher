/* Runs tests/vectors.json against the website's JavaScript (cipher.js, print_layout.js).
   Used by tests/test_js_parity.py (inside QJSEngine) and tests/js/run.html (in a browser). Returns { count, fails }. */
function runVectors(V, TagCipher, TagLayout) {
  var fails = [], count = 0;
  function eq(name, got, want) {
    count++;
    if (JSON.stringify(got) !== JSON.stringify(want)) fails.push(name + ': got ' + JSON.stringify(got) + ' want ' + JSON.stringify(want));
  }
  V.cipher.forEach(function (c, i) {
    eq('cipher[' + i + '] encrypt', TagCipher.encrypt(c.text, c.shift), c.enc);
    eq('cipher[' + i + '] round trip', TagCipher.encrypt(TagCipher.decrypt(c.enc, c.shift), c.shift), c.enc);
  });
  V.normalize.forEach(function (c, i) { eq('normalize[' + i + ']', TagLayout.normalize(c['in']), c.out); });
  V.rows.forEach(function (c, i) {
    eq('rows[' + i + ']', TagLayout.splitRows(c.text, c.cols).map(function (r) { return [r.line, r.cont, r.text]; }), c.rows);
  });
  V.cells.forEach(function (c, i) { eq('cells[' + i + ']', TagLayout.cells(c.text, c.add_lines), c.cells); });
  V.longest.forEach(function (c, i) { eq('longest[' + i + ']', TagLayout.longestLine(c.text), c.n); });
  V.fit.forEach(function (c, i) { eq('fit[' + i + ']', TagLayout.fitScale(c.max_chars, c.printable_w, c.cell_w_100), c.scale); });
  V.paginate.forEach(function (c, i) { eq('paginate[' + i + ']', TagLayout.paginate(c.heights, c.first, c.rest), c.pages); });
  V.metrics.forEach(function (c, i) { eq('metrics[' + i + ']', TagLayout.metrics(c.scale, c.width_ratio, c.cap_ratio), c.m); });
  V.printable.forEach(function (c, i) {
    var m = c.margins;
    eq('printable[' + i + ']', TagLayout.printable(c.page, c.landscape, m[0], m[1], m[2], m[3]), [c.w, c.h]);
  });
  V.build.forEach(function (c) {
    var a = c.args;
    var b = TagLayout.build(a.code, a.plain, a.include_plain, a.add_lines, a.scale, a.width_ratio, a.cap_ratio, a.page, a.landscape,
                            a.top, a.bottom, a.left, a.right, a.header_h, a.footer_h || 0);
    var tag = 'build[' + c.name + '] ';
    eq(tag + 'cols', b.cols, c.cols);
    eq(tag + 'rows', b.rows.map(function (r) { return [r.line, r.cont, r.text, r.kind]; }), c.rows);
    eq(tag + 'heights', b.heights, c.heights);
    eq(tag + 'pages', b.pages, c.pages);
    eq(tag + 'metrics', b.metrics, c.metrics);
    eq(tag + 'printable', [b.printable_w, b.printable_h], c.printable);
  });
  return { count: count, fails: fails };
}
if (typeof module !== 'undefined' && module.exports) module.exports = runVectors;
