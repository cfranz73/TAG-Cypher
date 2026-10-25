/* TAG Cypher - pure cipher functions (mirror of cipher.py). Works in a browser and in QJSEngine / Node. */
var TagCipher = (function () {
  'use strict';
  var ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
  function mod(a, n) { return ((a % n) + n) % n; }
  function shiftText(text, s) {
    return Array.from(text).map(function (ch) {
      var up = ch.toUpperCase();
      if (up.length === 1 && up >= 'A' && up <= 'Z') return ALPHABET[mod(up.charCodeAt(0) - 65 + s, 26)];
      return ch;
    }).join('');
  }
  return {
    encrypt: function (t, s) { return shiftText(t, s); },
    decrypt: function (t, s) { return shiftText(t, -s); }
  };
})();
if (typeof module !== 'undefined' && module.exports) module.exports = TagCipher;
