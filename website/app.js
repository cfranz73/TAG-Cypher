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
  function shiftText(text, s) {
    return text.replace(/[a-zA-Z]/g, function (ch) {
      return ALPHABET[mod(ch.toUpperCase().charCodeAt(0) - 65 + s)];
    });
  }
  function encrypt(t, s) { return shiftText(t, s); }
  function decrypt(t, s) { return shiftText(t, -s); }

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
  var PURPLE = '#b44cff', PURPLE_DIM = '#8a3fc4', BLACK = '#0b0910', BLACK_INNER = '#15111d';
  var FONT = '"Arial Black", "Segoe UI Black", Arial, Helvetica, sans-serif';
  var drawQueued = false;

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
    ctx.fillStyle = PURPLE; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.font = '900 ' + Math.round(R * 0.16) + 'px ' + FONT;
    ctx.fillText('TAG', 0, -R * 0.09); ctx.fillText('CYPHER', 0, R * 0.09);
    ctx.save();                                         // outer letters
    ctx.rotate(TURN * q * STEP * Math.PI / 180);
    drawLetters(R * 0.86, R * 0.15);
    ctx.restore();

    var g = ctx.createRadialGradient(0, -R * 1.03, 0, 0, -R * 1.03, R * 0.12);   // marker glow + triangle
    g.addColorStop(0, 'rgba(180,76,255,.55)'); g.addColorStop(1, 'rgba(180,76,255,0)');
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
  function refreshText() {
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

  function setMuted(m) {
    muted = m; save({ muted: m });
    $('muteBtn').textContent = m ? '🔇 Sound off' : '🔊 Sound on';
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
    $('pageCode').textContent = code; $('pageKey').textContent = keyLine();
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
  $('colorIn').addEventListener('input', applyPreview);
  $('printBtn').addEventListener('click', function () { applyPreview(); window.print(); });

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

  /* ------------------------------------------------------------------ start */
  if (typeof settings.key === 'number') { p = mod(settings.key); }
  window.addEventListener('pagehide', function () { save({ key: rel() }); });
  setKey(rel());
  setMode(false);
  resize();
  updateKeyLabel();
  setMuted(muted);

  window.TAGCypher = { encrypt: encrypt, decrypt: decrypt };   // handy for testing in the console
})();
