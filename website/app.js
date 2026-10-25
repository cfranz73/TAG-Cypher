/* TAG Cypher – web version. No libraries, no server needed. */
(function () {
  'use strict';

  var ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
  var N = 26, STEP = 360 / N;

  // Turning the inner ring COUNTER-clockwise raises the key (so at key 3 the inner D sits under the outer A).
  // Set to true to make clockwise raise the key instead.
  var CLOCKWISE_RAISES_KEY = false;
  var TURN = CLOCKWISE_RAISES_KEY ? 1 : -1;

  var OUTER_BAND = 0.72;   // grabbing outside this fraction of the ring turns the outer ring
  var INF_SPEED = 10, INF_RAMP_S = 2;   // endless spin: letters per second, seconds to speed up
  var SNAP_MS = 120, SPIN_MS = 12000, WINDUP_MS = 1000, WINDUP_STEPS = 1, OUTER_DELAY_MS = 1330, OUTER_TURNS = [2, 4];

  function mod(a, n) { n = n || N; return ((a % n) + n) % n; }
  function randInt(a, b) { return a + Math.floor(Math.random() * (b - a + 1)); }
  function $(id) { return document.getElementById(id); }

  /* ------------------------------------------------------------------ cipher */
  // the pure cipher lives in cipher.js (mirror of cipher.py; both are tested against tests/vectors.json)
  function encrypt(t, s) { return TagCipher.encrypt(t, s); }
  function decrypt(t, s) { return TagCipher.decrypt(t, s); }

  /* ------------------------------------------------------------------ storage (never fatal) */
  function load() { try { return JSON.parse(localStorage.getItem('tagcypher') || '{}') || {}; } catch (e) { return {}; } }
  function save(o) { try { localStorage.setItem('tagcypher', JSON.stringify(Object.assign(load(), o))); } catch (e) {} }
  var settings = load();

  /* ------------------------------------------------------------------ sounds */
  var muted = !!settings.muted;
  function mkAudio(src) { var a = new Audio(src); a.preload = 'auto'; return a; }
  var sfx = {
    spin: mkAudio('sounds/wheel_spin.mp3'),
    boing: mkAudio('sounds/cartoon-sound-single-boing.mp3'),
    blink: mkAudio('sounds/cartoon_blink.mp3'),
    clicks: [0, 1, 2, 3].map(function () { return mkAudio('sounds/ploep_dial_click.mp3'); }),
    next: 0
  };
  function play(a) {
    if (muted) return;
    try { a.currentTime = 0; var p = a.play(); if (p && p.catch) p.catch(function () {}); } catch (e) {}
  }
  function click() { play(sfx.clicks[sfx.next]); sfx.next = (sfx.next + 1) % sfx.clicks.length; }
  function stopSpinSound() { try { sfx.spin.pause(); sfx.spin.currentTime = 0; } catch (e) {} }

  /* ------------------------------------------------------------------ ring state */
  var p = 0;            // inner ring position (letter steps)
  var q = 0;            // outer ring position (letter steps)
  var curKey = 0;
  var spinning = false, quiet = false, dragging = false;
  var tweens = [], targetP = 0;

  function rel() { return mod(Math.round(p - q)); }
  function letters() { return [ALPHABET[mod(Math.round(-TURN * q))], ALPHABET[mod(Math.round(-TURN * p))]]; }

  var easeOutCubic = function (t) { return 1 - Math.pow(1 - t, 3); };

  function tween(ms, ease, onUpdate, onDone) {
    var start = null, id = 0, dead = false;
    function frame(now) {
      if (dead) return;
      if (start === null) start = now;
      var t = Math.min(1, (now - start) / ms);
      onUpdate(ease ? ease(t) : t);
      if (t >= 1) { dead = true; tweens = tweens.filter(function (x) { return x !== h; }); if (onDone) onDone(); }
      else id = requestAnimationFrame(frame);
    }
    var h = { cancel: function () { dead = true; cancelAnimationFrame(id); } };
    tweens.push(h);
    id = requestAnimationFrame(frame);
    return h;
  }
  var infId = 0, infOn = false;
  function setInfUI(on) { var b = $('infBtn'); b.setAttribute('aria-pressed', String(on)); }
  function haltInfinite() { if (infOn) { infOn = false; cancelAnimationFrame(infId); setInfUI(false); } }
  function stopAll() { haltInfinite(); tweens.forEach(function (t) { t.cancel(); }); tweens = []; }
  function isMoving() { return dragging || spinning || infOn || tweens.length > 0; }   // the logo only shows when the wheel has stopped
  function endSpin() { if (spinning) { spinning = false; sfx.spin.loop = false; stopSpinSound(); } }

  function setKey(k) { if (k !== curKey) { curKey = k; refreshText(); } }
  function tick() {
    var k = rel();
    if (k !== curKey && !spinning && !quiet) click();
    setKey(k);
    changed();
  }
  function settle() {
    p = mod(Math.round(p)); q = mod(Math.round(q));
    setKey(rel());
    changed();
  }

  function animateTo(target, q_) {
    stopAll(); endSpin();
    q = Math.round(q);
    quiet = !!q_;
    targetP = target;
    var from = p;
    if (Math.abs(target - from) < 1e-6) { p = mod(target); setKey(rel()); changed(); return; }
    tween(SNAP_MS, easeOutCubic, function (t) { p = from + (target - from) * t; tick(); }, settle);
  }
  function setKeyTo(k, q_) {
    var diff = mod(Math.round(q) + k - p + N / 2) - N / 2;
    animateTo(p + diff, q_);
  }
  function step(n) {
    var base = tweens.length && !spinning ? Math.round(targetP) : Math.round(p);
    animateTo(base + n);
  }
  function tweenQ(from, to) {
    if (from === to) return;
    tween(SNAP_MS, easeOutCubic, function (t) { q = from + (to - from) * t; tick(); }, settle);
  }

  function moveOuterTo(target) {
    stopAll(); endSpin(); quiet = false;
    if (Math.abs(target - q) < 1e-6) { settle(); return; }
    var from = q;
    tween(SNAP_MS, easeOutCubic, function (t) { q = from + (target - from) * t; tick(); }, settle);
  }
  function onOuterBand(e) {
    var r = canvas.getBoundingClientRect(), dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height / 2);
    return Math.hypot(dx, dy) > r.width / 2 * 0.93 * OUTER_BAND;
  }

  function reset() {
    play(sfx.blink);
    stopAll(); endSpin();
    var q0 = Math.round(q); q = q0;
    var home = Math.round(q0 / N) * N;
    var diff = mod(home - p + N / 2) - N / 2;
    animateTo(p + diff, true);
    tweenQ(q0, home);
  }
  function randomKey() {
    play(sfx.boing);
    stopAll(); endSpin();
    var q0 = Math.round(q); q = q0;
    var newQ = q0 + randInt(-13, 13);
    var choices = []; for (var i = 0; i < N; i++) if (i !== curKey) choices.push(i);
    var k = choices[randInt(0, choices.length - 1)];
    var diff = mod(newQ + k - p + N / 2) - N / 2;
    animateTo(p + diff, true);
    tweenQ(q0, newQ);
  }

  function ramp(tau) {
    if (tau <= 0) return 0;
    if (tau < INF_RAMP_S) return INF_SPEED * tau * tau / (2 * INF_RAMP_S);
    return INF_SPEED * (tau - INF_RAMP_S / 2);
  }
  // Endless spin: like Spin (wind-up, outer ring joins later, other way) but it never stops by itself.
  function infinite() {
    if (infOn) { stopInfinite(); return; }
    stopAll(); endSpin();
    spinning = true;
    sfx.spin.loop = true; play(sfx.spin);
    var start = Math.round(p); q = Math.round(q);
    var qStart = q, sign = Math.random() < 0.5 ? -1 : 1, t0 = performance.now(), w = WINDUP_MS / 1000;
    infOn = true; setInfUI(true);
    function frame(now) {
      if (!infOn) return;
      var t = (now - t0) / 1000, back;
      if (t < w) back = -WINDUP_STEPS * (1 - Math.cos(Math.PI * t / w)) / 2;
      else back = -WINDUP_STEPS + ramp(t - w);
      p = start + sign * back;
      q = qStart - sign * ramp(t - OUTER_DELAY_MS / 1000);
      tick();
      infId = requestAnimationFrame(frame);
    }
    infId = requestAnimationFrame(frame);
  }
  function stopInfinite() {
    if (!infOn) return;
    haltInfinite(); endSpin(); quiet = false;
    var p0 = p, q0 = q, pt = Math.round(p0), qt = Math.round(q0);
    tween(SNAP_MS, easeOutCubic, function (t) { p = p0 + (pt - p0) * t; q = q0 + (qt - q0) * t; tick(); }, settle);
  }

  function spin() {
    stopAll();
    spinning = true;
    sfx.spin.loop = false; play(sfx.spin);
    var start = Math.round(p); q = Math.round(q);
    var qStart = q;
    var sign = Math.random() < 0.5 ? -1 : 1;
    var dist = sign * (randInt(3, 5) * N + randInt(0, N - 1));
    var qDist = -sign * (randInt(OUTER_TURNS[0], OUTER_TURNS[1]) * N + randInt(0, N - 1));
    var split = WINDUP_MS / SPIN_MS, back = WINDUP_STEPS / Math.abs(dist);
    tween(SPIN_MS, null, function (t) {
      var f;
      if (t < split) f = -back * (1 - Math.cos(Math.PI * t / split)) / 2;
      else { var v = (t - split) / (1 - split); f = -back + (1 + back) * (1 - Math.pow(1 - v, 4)); }
      p = start + dist * f;
      var o = Math.max(0, (t * SPIN_MS - OUTER_DELAY_MS) / (SPIN_MS - OUTER_DELAY_MS));
      o = 1 - Math.pow(1 - o, 4);
      q = qStart + qDist * o;
      tick();
    }, function () { endSpin(); settle(); });
  }

  /* ------------------------------------------------------------------ drawing */
  var canvas = $('ring'), ctx = canvas.getContext('2d');
  /* ---- colour helpers and Theme Color (re-tints every --t-rrggbb token and the ring) ---- */
  function hexRgb(h) { h = h.replace('#', ''); if (h.length === 3) h = h.replace(/(.)/g, '$1$1'); var n = parseInt(h, 16); return [(n >> 16) & 255, (n >> 8) & 255, n & 255]; }
  function rgbHex(r, g, b) { return '#' + [r, g, b].map(function (v) { return ('0' + Math.max(0, Math.min(255, Math.round(v))).toString(16)).slice(-2); }).join(''); }
  function rgbHsl(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    var mx = Math.max(r, g, b), mn = Math.min(r, g, b), l = (mx + mn) / 2, h = 0, s = 0, d = mx - mn;
    if (d) {
      s = l > 0.5 ? d / (2 - mx - mn) : d / (mx + mn);
      h = mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
      h /= 6;
    }
    return [h, s, l];
  }
  function hslRgb(h, s, l) {
    function f(p, q, t) { t = mod(t, 1); return t < 1 / 6 ? p + (q - p) * 6 * t : t < 1 / 2 ? q : t < 2 / 3 ? p + (q - p) * (2 / 3 - t) * 6 : p; }
    if (!s) return [l * 255, l * 255, l * 255];
    var q = l < 0.5 ? l * (1 + s) : l + s - l * s, p = 2 * l - q;
    return [f(p, q, h + 1 / 3) * 255, f(p, q, h) * 255, f(p, q, h - 1 / 3) * 255];
  }
  function rgbHsv(r, g, b) {
    r /= 255; g /= 255; b /= 255;
    var mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn, h = 0;
    if (d) { h = mx === r ? (g - b) / d + (g < b ? 6 : 0) : mx === g ? (b - r) / d + 2 : (r - g) / d + 4; h /= 6; }
    return [h, mx ? d / mx : 0, mx];
  }
  function hsvRgb(h, s, v) {
    var i = Math.floor(h * 6), f = h * 6 - i, p = v * (1 - s), q = v * (1 - f * s), t = v * (1 - (1 - f) * s);
    var rgb = [[v, t, p], [q, v, p], [p, v, t], [p, q, v], [t, p, v], [v, p, q]][mod(i, 6)];
    return [rgb[0] * 255, rgb[1] * 255, rgb[2] * 255];
  }
  var THEME_REF = '#b44cff', tDh = 0, tSat = 1, themeHex = THEME_REF;
  function T(hex, alpha) {                       // a colour from the original palette, re-tinted for the current theme
    var c = hexRgb(hex), hsl = rgbHsl(c[0], c[1], c[2]);
    var rgb = hslRgb(mod(hsl[0] + tDh, 1), Math.max(0, Math.min(1, hsl[1] * tSat)), hsl[2]);
    return alpha === undefined ? rgbHex(rgb[0], rgb[1], rgb[2]) : 'rgba(' + rgb.map(Math.round).join(',') + ',' + alpha + ')';
  }
  var PURPLE, PURPLE_DIM, BLACK, BLACK_INNER;
  var THEME_HEXES = getComputedStyle(document.documentElement).getPropertyValue('--theme-hexes').replace(/["']/g, '').trim().split(/\s+/).filter(Boolean);
  function applyTheme(hex, noSave) {
    var c = hexRgb(hex), r = hexRgb(THEME_REF), ch = rgbHsl(c[0], c[1], c[2]), rh = rgbHsl(r[0], r[1], r[2]);
    tDh = ch[1] === 0 ? 0 : mod(ch[0] - rh[0], 1);       // grey has no hue: keep the hue, drop the saturation
    tSat = rh[1] ? Math.min(1, ch[1] / rh[1]) : 1;
    themeHex = hex;
    THEME_HEXES.forEach(function (h) { document.documentElement.style.setProperty('--t-' + h, T('#' + h)); });
    PURPLE = T('#b44cff'); PURPLE_DIM = T('#8a3fc4'); BLACK = T('#0b0910'); BLACK_INNER = T('#15111d');
    if (!noSave) save({ theme: hex });
    changed();
  }
  PURPLE = T('#b44cff'); PURPLE_DIM = T('#8a3fc4'); BLACK = T('#0b0910'); BLACK_INNER = T('#15111d');
  var FONT = '"Arial Black", "Segoe UI Black", Arial, Helvetica, sans-serif';
  var drawQueued = false;
  var logo = new Image();                      // hub logo (shown when the key reads C -> F)
  logo.onload = function () { changed(); };
  logo.src = 'art/bg/tagteam.jpg';

  function changed() { if (!drawQueued) { drawQueued = true; requestAnimationFrame(draw); } updateKeyLabel(); }

  function drawLetters(radius, px) {
    ctx.font = '900 ' + Math.max(6, Math.round(px)) + 'px ' + FONT;
    ctx.fillStyle = PURPLE; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    for (var i = 0; i < N; i++) {
      ctx.save(); ctx.rotate(i * STEP * Math.PI / 180); ctx.translate(0, -radius);
      ctx.fillText(ALPHABET[i], 0, 0); ctx.restore();
    }
  }
  function circle(r, fill) {
    ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2);
    ctx.fillStyle = fill; ctx.fill(); ctx.stroke();
  }
  function draw() {
    drawQueued = false;
    var w = canvas.width, h = canvas.height;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, w, h);
    var R = Math.min(w, h) / 2 * 0.93;
    ctx.translate(w / 2, h / 2);
    ctx.lineWidth = Math.max(1.5, R * 0.012); ctx.strokeStyle = PURPLE_DIM;

    circle(R, BLACK);                                   // outer band
    ctx.save();                                         // inner band (turns)
    ctx.rotate(TURN * p * STEP * Math.PI / 180);
    circle(R * 0.72 - R * 0.015, BLACK_INNER);
    drawLetters(R * 0.58, R * 0.105);
    ctx.restore();
    circle(R * 0.44, BLACK);                            // hub
    var lt = letters();
    if (lt[0] === 'C' && lt[1] === 'F' && !isMoving() && logo.complete && logo.naturalWidth) {
      // when the Secret Key reads C -> F the hub shows the logo, masked to the circle
      var inner = R * 0.44 - ctx.lineWidth / 2, side = R * 0.88 * 0.86;
      ctx.save();
      ctx.beginPath(); ctx.arc(0, 0, inner, 0, Math.PI * 2); ctx.clip();
      ctx.fillStyle = '#fff'; ctx.fillRect(-R * 0.44, -R * 0.44, R * 0.88, R * 0.88);
      ctx.drawImage(logo, -side / 2, -side / 2, side, side);
      ctx.restore();
    } else {
      ctx.fillStyle = PURPLE; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.font = '900 ' + Math.round(R * 0.16) + 'px ' + FONT;
      ctx.fillText('TAG', 0, -R * 0.09); ctx.fillText('CYPHER', 0, R * 0.09);
    }
    ctx.save();                                         // outer letters
    ctx.rotate(TURN * q * STEP * Math.PI / 180);
    drawLetters(R * 0.86, R * 0.15);
    ctx.restore();

    var g = ctx.createRadialGradient(0, -R * 1.03, 0, 0, -R * 1.03, R * 0.12);   // marker glow + triangle
    g.addColorStop(0, T('#b44cff', 0.55)); g.addColorStop(1, T('#b44cff', 0));
    ctx.fillStyle = g; ctx.beginPath(); ctx.arc(0, -R * 1.03, R * 0.12, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#fff'; ctx.strokeStyle = PURPLE; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.moveTo(-R * 0.045, -R * 1.075); ctx.lineTo(R * 0.045, -R * 1.075); ctx.lineTo(0, -R * 0.985); ctx.closePath();
    ctx.fill(); ctx.stroke();
  }
  function resize() {
    var dpr = window.devicePixelRatio || 1, s = Math.max(200, Math.round(canvas.clientWidth * dpr));
    if (canvas.width !== s) { canvas.width = s; canvas.height = s; }
    changed();
  }
  window.addEventListener('resize', resize);

  /* ------------------------------------------------------------------ ring input */
  var lastAngle = 0, total = 0, grabP = 0, dragOuter = false;
  function angleAt(e) {
    var r = canvas.getBoundingClientRect();
    return Math.atan2(e.clientY - (r.top + r.height / 2), e.clientX - (r.left + r.width / 2)) * 180 / Math.PI;
  }
  canvas.addEventListener('pointerdown', function (e) {
    if (e.button !== undefined && e.button !== 0) return;
    var r = canvas.getBoundingClientRect(), dx = e.clientX - (r.left + r.width / 2), dy = e.clientY - (r.top + r.height / 2);
    if (Math.hypot(dx, dy) > r.width / 2 * 1.05) return;
    canvas.focus({ preventScroll: true });
    if (infOn) { stopInfinite(); e.preventDefault(); return; }   // a click on the wheel stops the endless spin
    stopAll(); endSpin(); q = Math.round(q); quiet = false;
    dragging = true; dragOuter = onOuterBand(e); lastAngle = angleAt(e); total = 0; grabP = dragOuter ? q : p;
    try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
    e.preventDefault();
  });
  canvas.addEventListener('pointermove', function (e) {
    if (!dragging) return;
    var a = angleAt(e), diff = mod(a - lastAngle + 180, 360) - 180;
    lastAngle = a; total += diff;
    if (dragOuter) q = grabP + TURN * total / STEP; else p = grabP + TURN * total / STEP;
    tick();
  });
  function release() { if (!dragging) return; dragging = false; if (dragOuter) moveOuterTo(Math.round(q)); else animateTo(Math.round(p)); }
  canvas.addEventListener('pointerup', release);
  canvas.addEventListener('pointercancel', release);
  var wheelBusy = false;
  canvas.addEventListener('wheel', function (e) {
    e.preventDefault();
    if (wheelBusy || !e.deltaY) return;
    wheelBusy = true; setTimeout(function () { wheelBusy = false; }, 70);
    var n = e.deltaY < 0 ? 1 : -1;
    if (onOuterBand(e)) moveOuterTo(Math.round(q) + n); else step(n);   // wheel over the big letters turns the outer ring
  }, { passive: false });
  canvas.addEventListener('keydown', function (e) {
    if (e.key === 'ArrowRight') { step(TURN); e.preventDefault(); }
    else if (e.key === 'ArrowLeft') { step(-TURN); e.preventDefault(); }
  });

  $('leftBtn').addEventListener('click', function () { step(-1); });
  $('rightBtn').addEventListener('click', function () { step(1); });
  $('resetBtn').addEventListener('click', reset);
  $('randBtn').addEventListener('click', randomKey);
  $('spinBtn').addEventListener('click', spin);
  $('infBtn').addEventListener('click', infinite);

  /* ------------------------------------------------------------------ text boxes */
  var input = $('input'), output = $('output'), cracking = false;

  function updateKeyLabel() { var l = letters(); $('keyLabel').textContent = 'Secret Key: ' + l[0] + ' → ' + l[1]; }
  // a tab is always 4 spaces (same rule as print_layout.py), so the screen shows exactly what the worksheet prints
  var FOUR = new Array(TagLayout.TAB_WIDTH + 1).join(' ');
  function expandTabs() {
    var v = input.value;
    if (v.indexOf('\t') < 0) return;
    var pos = input.selectionStart, before = (v.slice(0, pos).match(/\t/g) || []).length;
    input.value = v.replace(/\t/g, FOUR);
    input.selectionStart = input.selectionEnd = pos + before * (TagLayout.TAB_WIDTH - 1);
  }
  input.addEventListener('keydown', function (e) {
    if (e.key === 'Tab' && !e.shiftKey && !e.ctrlKey && !e.altKey && !e.metaKey) {   // Tab types 4 spaces (Shift+Tab still leaves the box)
      e.preventDefault();
      document.execCommand('insertText', false, FOUR);
    }
  });
  function refreshText() {
    expandTabs();
    var t = input.value;
    output.value = cracking ? decrypt(t, curKey) : encrypt(t, curKey);
  }
  function setMode(crack) {
    cracking = crack;
    $('modeMake').classList.toggle('on', !crack); $('modeCrack').classList.toggle('on', crack);
    $('inLabel').textContent = crack ? 'Secret Code (paste it here)' : 'Your Message';
    $('outLabel').textContent = crack ? 'Your Message' : 'Secret Code';
    input.placeholder = crack ? 'Paste a secret code here…' : 'Type your message here…';
    refreshText();
  }
  $('modeMake').addEventListener('click', function () { setMode(false); });
  $('modeCrack').addEventListener('click', function () { setMode(true); });
  input.addEventListener('input', refreshText);

  var toastTimer;
  function toast(msg) {
    var t = $('toast'); t.textContent = msg; clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.textContent = ''; }, 3500);
  }
  function copyText(text, done) {
    function fallback() {
      var ta = document.createElement('textarea'); ta.value = text; ta.style.position = 'fixed'; ta.style.opacity = '0';
      document.body.appendChild(ta); ta.select();
      var ok = false; try { ok = document.execCommand('copy'); } catch (e) {}
      document.body.removeChild(ta); toast(ok ? 'Copied!' : 'Could not copy – select the text and press Ctrl+C.'); if (done) done(ok);
    }
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(function () { toast('Copied!'); if (done) done(true); }, fallback);
    else fallback();
  }
  $('copyIn').addEventListener('click', function () { copyText(input.value); });
  $('copyKey').addEventListener('click', function () {
    var b = this;
    copyText($('keyLabel').textContent, function (ok) {
      if (!ok) return;
      b.classList.add('done'); b.title = 'Copied!';
      setTimeout(function () { b.classList.remove('done'); b.title = 'Copy the Secret Key'; }, 1500);
    });
  });
  $('copyAll').addEventListener('click', function () {
    var code = cracking ? input.value : output.value;
    if (!code.trim()) { toast('Type a message first, then press Copy Key & Code.'); input.focus(); return; }
    copyText(code + '\n\n' + keyLine());
  });
  $('copyOut').addEventListener('click', function () { copyText(output.value); });
  $('clearIn').addEventListener('click', function () { input.value = ''; refreshText(); input.focus(); });
  $('clearOut').addEventListener('click', function () { output.value = ''; });   // refills on the next change
  $('pasteIn').addEventListener('click', function () {
    input.focus();
    if (navigator.clipboard && navigator.clipboard.readText) {
      navigator.clipboard.readText().then(function (txt) {
        var s = input.selectionStart, e = input.selectionEnd;
        input.value = input.value.slice(0, s) + txt + input.value.slice(e);
        input.selectionStart = input.selectionEnd = s + txt.length;
        refreshText();
      }, function () { toast('Click in the box and press Ctrl+V to paste.'); });
    } else toast('Click in the box and press Ctrl+V to paste.');
  });

  var SPK_ON = '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9.5v5h4l5 4v-13l-5 4z" fill="currentColor"></path><path d="M16.5 8.5a5 5 0 0 1 0 7M19 6a8.5 8.5 0 0 1 0 12"></path></svg>';
  var SPK_OFF = '<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 9.5v5h4l5 4v-13l-5 4z" fill="currentColor"></path><path d="M17 9.5l5 5M22 9.5l-5 5"></path></svg>';
  function setMuted(m) {
    muted = m; save({ muted: m });
    $('muteBtn').innerHTML = m ? SPK_OFF : SPK_ON;
    $('muteBtn').title = m ? 'Sound is off (click to turn on)' : 'Sound is on (click to mute)';
    $('muteBtn').setAttribute('aria-label', m ? 'Sound off' : 'Sound on');
    $('muteBtn').setAttribute('aria-pressed', String(m));
    if (m) stopSpinSound();
  }
  $('muteBtn').addEventListener('click', function () { setMuted(!muted); });

  /* ------------------------------------------------------------------ preview */
  var FONTS = ['Georgia', 'Times New Roman', 'Palatino Linotype', 'Garamond', 'Book Antiqua', 'Arial', 'Verdana', 'Trebuchet MS',
    'Tahoma', 'Segoe UI', 'Courier New', 'Consolas', 'Impact', 'Comic Sans MS', 'Segoe Script', 'Lucida Handwriting',
    'Brush Script MT', 'Papyrus', 'Copperplate', 'Chalkduster', 'serif', 'sans-serif', 'monospace', 'cursive', 'fantasy'];
  var fontSel = $('fontSel');
  function addFont(name) {
    var o = document.createElement('option'); o.value = name; o.textContent = name; o.style.fontFamily = '"' + name + '"';
    fontSel.appendChild(o);
  }
  FONTS.forEach(addFont);
  fontSel.value = settings.font && FONTS.indexOf(settings.font) >= 0 ? settings.font : 'Georgia';
  $('sizeIn').value = settings.size || 36;
  $('colorIn').value = settings.color || '#3b1f0a';
  $('colorDot').style.setProperty('--dot', $('colorIn').value);

  /* ---- backgrounds (the list comes from art/backgrounds.js, which build_exe.bat regenerates from the art folder) ---- */
  var BGS = window.TAG_BACKGROUNDS || [], bgIndex = 0, bgList = $('bgList');
  function bgSet(i, noSave) {
    if (!BGS.length) return;
    bgIndex = mod(i, BGS.length);
    var b = BGS[bgIndex], page = $('page');
    $('pageImg').src = b.file;
    sizePage(b);
    $('bgCurImg').src = b.thumb; $('bgCurName').textContent = b.name;
    Array.prototype.forEach.call(bgList.children, function (li, k) { li.setAttribute('aria-selected', String(k === bgIndex)); });
    if (!noSave) save({ bg: b.id });
    if (!$('preview').hidden) applyPreview();
  }
  var landscape = !!settings.landscape;
  function sizePage(b) {
    var page = $('page');
    page.classList.toggle('landscape', landscape);
    page.style.setProperty('--arp', String(b.w / b.h));                       // the picture's own (portrait) proportions
    page.style.setProperty('--ar', landscape ? b.h + ' / ' + b.w : b.w + ' / ' + b.h);
    page.style.setProperty('--arn', String(landscape ? b.h / b.w : b.w / b.h));
    page.style.setProperty('--u', String(landscape ? 612 * b.h / b.w : 612));  // short side of the page = 612 units
  }
  function setOrientation(l, noSave) {
    landscape = l;
    $('portraitBtn').setAttribute('aria-pressed', String(!l));
    $('landscapeBtn').setAttribute('aria-pressed', String(l));
    if (BGS.length) sizePage(BGS[bgIndex]);
    if (!noSave) save({ landscape: l });
    if (!$('preview').hidden) applyPreview();
  }
  $('portraitBtn').addEventListener('click', function () { setOrientation(false); });
  $('landscapeBtn').addEventListener('click', function () { setOrientation(true); });
  function bgClose() { bgList.hidden = true; $('bgBtn').setAttribute('aria-expanded', 'false'); }
  if (!BGS.length) $('bgRow').hidden = true;
  BGS.forEach(function (b, k) {
    var li = document.createElement('li'), im = document.createElement('img'), sp = document.createElement('span');
    li.setAttribute('role', 'option'); im.src = b.thumb; im.alt = ''; sp.textContent = b.name;
    li.appendChild(im); li.appendChild(sp);
    li.addEventListener('click', function () { bgSet(k); bgClose(); });
    bgList.appendChild(li);
  });
  $('bgBtn').addEventListener('click', function () {
    var open = bgList.hidden; bgList.hidden = !open; this.setAttribute('aria-expanded', String(open));
    if (open && bgList.children[bgIndex]) bgList.children[bgIndex].scrollIntoView({ block: 'nearest' });
  });
  $('bgUp').addEventListener('click', function () { bgSet(bgIndex - 1); });
  $('bgDown').addEventListener('click', function () { bgSet(bgIndex + 1); });
  document.addEventListener('click', function (e) { if (!e.target.closest('.bgpick')) bgClose(); });
  var savedBg = BGS.findIndex(function (b) { return b.id === settings.bg; });
  bgSet(savedBg >= 0 ? savedBg : 0, true);
  setOrientation(landscape, true);

  function applyPreview() {
    var size = Math.min(120, Math.max(10, parseInt($('sizeIn').value, 10) || 36));
    var page = $('page'), code = $('pageCode');
    code.style.fontFamily = '"' + fontSel.value + '", cursive, serif';
    page.style.setProperty('--ink', $('colorIn').value);
    var box = $('pageText');
    page.style.setProperty('--size', size);
    var s = size;
    while (s > 8 && box.scrollHeight > box.clientHeight + 1) { s -= 2; page.style.setProperty('--size', s); }   // shrink to fit
    save({ font: fontSel.value, size: size, color: $('colorIn').value });
  }
  function keyLine() { var l = letters(); return 'Secret Key: ' + l[0] + ' → ' + l[1] + ' (turn your ring so ' + l[0] + ' lines up with ' + l[1] + ')'; }
  function openPreview() {
    var code = cracking ? input.value : output.value;
    if (!code.trim()) { toast('Type a message first, then press Preview.'); input.focus(); return; }
    $('pageCode').textContent = code; $('pageKey').textContent = keyLine().replace(' (', String.fromCharCode(10) + '(');
    $('preview').hidden = false;
    applyPreview();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(applyPreview);
    $('closeBtn').focus();
  }
  function closePreview() { $('preview').hidden = true; $('previewBtn').focus(); }
  $('previewBtn').addEventListener('click', openPreview);
  $('closeBtn').addEventListener('click', closePreview);
  $('preview').addEventListener('click', function (e) { if (e.target === this) closePreview(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !$('preview').hidden) closePreview(); });
  fontSel.addEventListener('change', applyPreview);
  $('sizeIn').addEventListener('input', applyPreview);
  $('colorBtn').addEventListener('click', function () {
    pickColor('Letter color', $('colorIn').value, function (hex) {
      $('colorIn').value = hex; $('colorDot').style.setProperty('--dot', hex); applyPreview();
    });
  });
  $('printBtn').addEventListener('click', function () {
    applyPreview();
    var st = $('pageStyle');
    if (!st) { st = document.createElement('style'); st.id = 'pageStyle'; document.head.appendChild(st); }
    st.textContent = '@page { size: letter ' + (landscape ? 'landscape' : 'portrait') + '; margin: 0; }';
    window.print();
  });

  // Chrome / Edge can list the fonts installed on this computer (after asking permission).
  if (window.queryLocalFonts) {
    $('localFonts').hidden = false;
    $('localFonts').addEventListener('click', function () {
      window.queryLocalFonts().then(function (list) {
        var seen = {}, names = [];
        list.forEach(function (f) { if (!seen[f.family]) { seen[f.family] = 1; names.push(f.family); } });
        names.sort();
        var cur = fontSel.value; fontSel.innerHTML = ''; names.forEach(addFont);
        fontSel.value = names.indexOf(cur) >= 0 ? cur : names[0];
        $('localFonts').hidden = true; applyPreview();
      }, function () { toast('No problem – you can still use the fonts in the list.'); });
    });
  }

  /* ------------------------------------------------------------------ personal note box (a small word processor) */
  (function () {
    var note = $('note'), bar = $('rtbar'), fsel = $('rtFont'), saved = null, timer;
    FONTS.forEach(function (f) {
      var o = document.createElement('option'); o.value = f; o.textContent = f; o.style.fontFamily = '"' + f + '"'; fsel.appendChild(o);
    });

    // keep the selection when the user clicks a toolbar control, then put it back before applying a style
    document.addEventListener('selectionchange', function () {
      var s = window.getSelection();
      if (s.rangeCount && note.contains(s.anchorNode)) { saved = s.getRangeAt(0).cloneRange(); syncBar(); }
    });
    function restore() {
      note.focus();
      if (saved) { var s = window.getSelection(); s.removeAllRanges(); s.addRange(saved); }
    }
    function exec(cmd, val) { restore(); try { document.execCommand('styleWithCSS', false, true); } catch (e) {} document.execCommand(cmd, false, val); store(); syncBar(); }
    function syncBar() {
      Array.prototype.forEach.call(bar.querySelectorAll('button[data-cmd]'), function (b) {
        var on = false; try { on = document.queryCommandState(b.dataset.cmd); } catch (e) {}
        b.classList.toggle('on', on);
      });
    }
    function store() {
      clearTimeout(timer);
      timer = setTimeout(function () { save({ note: note.innerHTML }); }, 400);   // save() ignores storage errors (e.g. too many pictures)
    }

    bar.addEventListener('mousedown', function (e) { if (e.target.closest('button.rt')) e.preventDefault(); });
    bar.addEventListener('click', function (e) {
      var b = e.target.closest('button[data-cmd]');
      if (b) exec(b.dataset.cmd, null);
    });
    fsel.addEventListener('change', function () { exec('fontName', fsel.value); });
    $('rtSize').addEventListener('change', function () { exec('fontSize', this.value); });
    var textHex = '#d9b3ff', markHex = '#fff176';
    $('rtColorBtn').addEventListener('click', function () {
      pickColor('Text color', textHex, function (hex) { textHex = hex; $('swText').style.setProperty('--c', hex); exec('foreColor', hex); });
    });
    $('rtMarkBtn').addEventListener('click', function () {
      pickColor('Highlight color', markHex, function (hex) { markHex = hex; $('swMark').style.setProperty('--c', hex); exec('hiliteColor', hex); });
    });
    $('swText').style.setProperty('--c', textHex);
    $('swMark').style.setProperty('--c', markHex);

    // pictures: shrink to a sensible size and embed in the message
    $('rtPic').addEventListener('click', function () { $('rtFile').click(); });
    $('rtFile').addEventListener('change', function () {
      var f = this.files && this.files[0], inp = this; if (!f) return;
      var fr = new FileReader();
      fr.onload = function () {
        var im = new Image();
        im.onload = function () {
          var w = Math.min(400, im.naturalWidth), h = Math.round(im.naturalHeight * w / im.naturalWidth);
          var cv = document.createElement('canvas'); cv.width = w; cv.height = h; cv.getContext('2d').drawImage(im, 0, 0, w, h);
          exec('insertImage', cv.toDataURL(f.type === 'image/png' ? 'image/png' : 'image/jpeg', 0.85));
        };
        im.src = fr.result;
      };
      fr.readAsDataURL(f); inp.value = '';
    });

    // paste as plain text (keeps the box tidy); typing and the toolbar do the styling
    note.addEventListener('paste', function (e) {
      var cd = e.clipboardData || window.clipboardData; if (!cd) return;
      e.preventDefault(); document.execCommand('insertText', false, cd.getData('text/plain'));
    });
    note.addEventListener('input', store);
    note.addEventListener('keyup', syncBar);
    note.addEventListener('mouseup', syncBar);

    $('clearNote').addEventListener('click', function () { note.innerHTML = ''; save({ note: '' }); note.focus(); });
    $('copyNote').addEventListener('click', function () {
      var html = note.innerHTML, text = note.innerText;
      if (!text.trim() && !note.querySelector('img')) { toast('Type a note first.'); return; }
      if (navigator.clipboard && window.ClipboardItem) {
        navigator.clipboard.write([new ClipboardItem({
          'text/html': new Blob([html], { type: 'text/html' }), 'text/plain': new Blob([text], { type: 'text/plain' })
        })]).then(function () { toast('Copied!'); }, function () { copyText(text); });
      } else copyText(text);
    });

    // load the last message (our own saved content; scripts and event handlers are removed to be safe)
    if (settings.note) {
      var tpl = document.createElement('template'); tpl.innerHTML = settings.note;
      Array.prototype.forEach.call(tpl.content.querySelectorAll('script,iframe,object,embed,link,style'), function (n) { n.remove(); });
      Array.prototype.forEach.call(tpl.content.querySelectorAll('*'), function (n) {
        Array.prototype.slice.call(n.attributes).forEach(function (a) { if (/^on/i.test(a.name)) n.removeAttribute(a.name); });
      });
      note.innerHTML = '';
      note.appendChild(tpl.content);
    }
  })();

  /* ------------------------------------------------------------------ Theme Color button */
  $('worksheetBtn').addEventListener('click', function () {
    var code = cracking ? input.value : output.value, plain = cracking ? output.value : input.value;
    if (!code.trim()) { toast('Type a message first, then press Worksheet.'); input.focus(); return; }
    TAGWorksheet.open({ code: code, plain: plain, keyLine: keyLine() });
  });
  $('themeBtn').addEventListener('click', function () {
    pickColor('Theme Color', themeHex, function (hex) { applyTheme(hex); });
  });

  /* ------------------------------------------------------------------ colour picker window (like the Windows app's) */
  var cd = { h: 0, s: 1, v: 1, onOk: null }, specCtx = $('cdSpec').getContext('2d');
  var BASIC = (function () {
    var out = [], hues = [0, 30, 55, 125, 180, 220, 275, 320], lights = [0.82, 0.68, 0.5, 0.36, 0.22];
    lights.forEach(function (l) { hues.forEach(function (h) { var rgb = hslRgb(h / 360, 0.85, l); out.push(rgbHex(rgb[0], rgb[1], rgb[2])); }); });
    for (var i = 0; i < 8; i++) { var g = Math.round(i * 255 / 7); out.push(rgbHex(g, g, g)); }
    return out;
  })();
  function cdRgb() { var c = hsvRgb(cd.h, cd.s, cd.v); return [Math.round(c[0]), Math.round(c[1]), Math.round(c[2])]; }
  function cdHex() { var c = cdRgb(); return rgbHex(c[0], c[1], c[2]); }
  function drawSpectrum() {
    var w = 220, h = 170, img = specCtx.createImageData(w, h), d = img.data;
    for (var y = 0; y < h; y++) for (var x = 0; x < w; x++) {
      var c = hsvRgb(x / w, 1 - y / (h - 1), cd.v), i = (y * w + x) * 4;
      d[i] = c[0]; d[i + 1] = c[1]; d[i + 2] = c[2]; d[i + 3] = 255;
    }
    specCtx.putImageData(img, 0, 0);
    var px = cd.h * w, py = (1 - cd.s) * (h - 1);
    specCtx.strokeStyle = '#000'; specCtx.lineWidth = 3; specCtx.beginPath(); specCtx.arc(px, py, 7, 0, 7); specCtx.stroke();
    specCtx.strokeStyle = '#fff'; specCtx.lineWidth = 1.5; specCtx.beginPath(); specCtx.arc(px, py, 7, 0, 7); specCtx.stroke();
  }
  function cdRefresh(skipFields) {
    var c = cdRgb(), hex = cdHex();
    $('cdSwatch').style.background = hex;
    drawSpectrum();
    if (!skipFields) {
      $('cdH').value = Math.round(cd.h * 359); $('cdS').value = Math.round(cd.s * 100); $('cdV').value = Math.round(cd.v * 100);
      $('cdR').value = c[0]; $('cdG').value = c[1]; $('cdB').value = c[2]; $('cdHex').value = hex;
    }
    $('cdVal').value = Math.round(cd.v * 100);
    Array.prototype.forEach.call(document.querySelectorAll('#colorDlg .cdgrid button'), function (b) { b.classList.toggle('sel', b.dataset.hex === hex); });
  }
  function cdSet(hex) {
    var c = hexRgb(hex), hsv = rgbHsv(c[0], c[1], c[2]);
    if (hsv[1] && hsv[2]) cd.h = hsv[0];       // grey / black have no hue: keep the old one
    cd.s = hsv[1]; cd.v = hsv[2];
    cdRefresh();
  }
  function customColors() { try { return JSON.parse(localStorage.getItem('tagcypher-custom') || '[]'); } catch (e) { return []; } }
  function renderGrids() {
    function fill(id, list, slots) {
      var g = $(id); g.innerHTML = '';
      for (var i = 0; i < slots; i++) {
        var b = document.createElement('button'); b.type = 'button';
        if (list[i]) { b.dataset.hex = list[i]; b.style.setProperty('--c', list[i]); b.title = list[i]; b.addEventListener('click', function () { cdSet(this.dataset.hex); }); }
        else { b.className = 'empty'; b.disabled = true; }
        g.appendChild(b);
      }
    }
    fill('cdBasic', BASIC, 48); fill('cdCustom', customColors(), 16);
  }
  function pickColor(title, hex, onOk) {
    $('cdTitle').textContent = title; cd.onOk = onOk;
    renderGrids(); cdSet(hex || '#ffffff');
    $('colorDlg').hidden = false; $('cdOk').focus();
  }
  function cdClose() { $('colorDlg').hidden = true; cd.onOk = null; }
  $('cdOk').addEventListener('click', function () { var cb = cd.onOk, hex = cdHex(); cdClose(); if (cb) cb(hex); });
  $('cdCancel').addEventListener('click', cdClose);
  $('colorDlg').addEventListener('click', function (e) { if (e.target === this) cdClose(); });
  document.addEventListener('keydown', function (e) { if (!$('colorDlg').hidden && e.key === 'Escape') { e.stopPropagation(); cdClose(); } }, true);
  var specDrag = false;
  function specPick(e) {
    var r = $('cdSpec').getBoundingClientRect();
    cd.h = Math.max(0, Math.min(0.9999, (e.clientX - r.left) / r.width)); cd.s = Math.max(0, Math.min(1, 1 - (e.clientY - r.top) / r.height));
    cdRefresh();
  }
  $('cdSpec').addEventListener('pointerdown', function (e) { specDrag = true; this.setPointerCapture(e.pointerId); specPick(e); });
  $('cdSpec').addEventListener('pointermove', function (e) { if (specDrag) specPick(e); });
  $('cdSpec').addEventListener('pointerup', function () { specDrag = false; });
  $('cdVal').addEventListener('input', function () { cd.v = this.value / 100; cdRefresh(); });
  ['cdH', 'cdS', 'cdV'].forEach(function (id) {
    $(id).addEventListener('input', function () {
      cd.h = Math.max(0, Math.min(359, +$('cdH').value || 0)) / 359 * 0.9999;
      cd.s = Math.max(0, Math.min(100, +$('cdS').value || 0)) / 100;
      cd.v = Math.max(0, Math.min(100, +$('cdV').value || 0)) / 100;
      cdRefresh(true);
    });
  });
  ['cdR', 'cdG', 'cdB'].forEach(function (id) {
    $(id).addEventListener('input', function () { cdSet(rgbHex(+$('cdR').value || 0, +$('cdG').value || 0, +$('cdB').value || 0)); });
  });
  $('cdHex').addEventListener('input', function () {
    var v = this.value.trim();
    if (/^#?[0-9a-fA-F]{6}$/.test(v)) cdSet(v.charAt(0) === '#' ? v : '#' + v);
  });
  $('cdAdd').addEventListener('click', function () {
    var hex = cdHex(), list = customColors().filter(function (h) { return h !== hex; }); list.unshift(hex);
    try { localStorage.setItem('tagcypher-custom', JSON.stringify(list.slice(0, 16))); } catch (e) {}
    renderGrids(); cdRefresh();
  });
  if (window.EyeDropper) {                     // Chrome / Edge: pick any colour from the screen
    $('cdEye').hidden = false;
    $('cdEye').addEventListener('click', function () {
      new window.EyeDropper().open().then(function (r) { cdSet(r.sRGBHex); }, function () {});
    });
  }

  /* ------------------------------------------------------------------ start */
  applyTheme(settings.theme || THEME_REF, true);
  if (typeof settings.key === 'number') { p = mod(settings.key); }
  window.addEventListener('pagehide', function () { save({ key: rel() }); });
  setKey(rel());
  setMode(false);
  resize();
  updateKeyLabel();
  setMuted(muted);

  window.TAGCypher = { encrypt: encrypt, decrypt: decrypt };   // handy for testing in the console
})();
