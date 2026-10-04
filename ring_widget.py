"""The interactive TAG Cypher ring."""
import math
import os
import time
import random
import sys

# Qt's FFmpeg backend hangs at the end of the spin MP3; Windows' own decoder is fine.
os.environ.setdefault("QT_MEDIA_BACKEND", "windows")

import theme
from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QUrl, QVariantAnimation, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
N = 26
STEP = 360.0 / N

# ---- DIRECTION SWITCH ------------------------------------------------------
# False: turning the inner ring COUNTER-clockwise raises the key. This is what
#        makes the picture agree with the cipher: at key 3 the inner "D" sits
#        under the outer "A", so A -> D and HELLO -> KHOOR.
# True:  turning clockwise raises the key instead (see README before using).
CLOCKWISE_RAISES_KEY = False
# -----------------------------------------------------------------------------
TURN_SIGN = 1 if CLOCKWISE_RAISES_KEY else -1  # screen rotation sign per key step

LOGO_PATH = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "art", "tagteamsoftware.png")
LOGO_KEY = ("C", "F")   # when the Secret Key reads C -> F the hub shows the logo instead of "TAG CYPHER"
LOGO_SCALE = 0.86       # logo width as a fraction of the hub diameter (the circle trims the square's corners)
_logo = None


def logo_pixmap() -> QPixmap:
    global _logo
    if _logo is None:
        _logo = QPixmap(LOGO_PATH)
        if not _logo.isNull():
            _logo = _logo.scaledToWidth(512, Qt.SmoothTransformation)
    return _logo


SOUND_DIR = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), "sounds")


class Sounds:
    """MP3 playback: a looping-free spin sound plus a small pool of players for rapid clicks."""

    def __init__(self):
        self._spin = self._make("wheel_spin.mp3")
        self._clicks = [self._make("ploep_dial_click.mp3") for _ in range(4)]
        self._boing = self._make("cartoon-sound-single-boing.mp3")
        self._blink = self._make("cartoon_blink.mp3")
        self._next = 0

    @staticmethod
    def _make(name):
        player = QMediaPlayer()
        out = QAudioOutput()
        player.setAudioOutput(out)
        player.setSource(QUrl.fromLocalFile(os.path.join(SOUND_DIR, name)))
        player._out = out  # keep the output alive with the player
        return player

    def click(self):
        p = self._clicks[self._next]
        self._next = (self._next + 1) % len(self._clicks)
        p.setPosition(0)
        p.play()

    def blink(self):
        self._blink.setPosition(0)
        self._blink.play()

    def boing(self):
        self._boing.setPosition(0)
        self._boing.play()

    def spin(self, loop: bool = False):
        self._spin.setLoops(QMediaPlayer.Infinite if loop else 1)
        self._spin.setPosition(0)
        self._spin.play()

    def stop_spin(self):
        self._spin.stop()


_sounds = None


def _snd() -> Sounds:
    global _sounds
    if _sounds is None:
        _sounds = Sounds()
    return _sounds


MUTED = False  # the Sound on/off button


def set_muted(muted: bool):
    global MUTED
    MUTED = muted
    if muted:
        stop_sound()


def play_click():
    if not MUTED:
        _snd().click()


def play_blink():
    if not MUTED:
        _snd().blink()


def play_boing():
    if not MUTED:
        _snd().boing()


def play_spin(loop: bool = False):
    if not MUTED:
        _snd().spin(loop)


def stop_sound():
    _snd().stop_spin()


PURPLE = QColor("#b44cff")
PURPLE_DIM = QColor("#8a3fc4")
BLACK = QColor("#0b0910")
BLACK_INNER = QColor("#15111d")


def apply_theme():
    """Re-tint the ring to the current theme colour (see theme.py)."""
    global PURPLE, PURPLE_DIM, BLACK, BLACK_INNER
    PURPLE = theme.qcolor("#b44cff")
    PURPLE_DIM = theme.qcolor("#8a3fc4")
    BLACK = theme.qcolor("#0b0910")
    BLACK_INNER = theme.qcolor("#15111d")
SNAP_MS = 120
SPIN_MS = 12000
WINDUP_MS = 1000      # slow backwards wind-up at the start of a spin
OUTER_DELAY_MS = 1330  # the outer ring starts spinning (the other way) this long after the inner one
OUTER_TURNS = (2, 4)   # the outer ring spins this many full turns (random in range) plus a random number of letters
INF_SPEED = 10.0      # letters per second once the endless spin is up to speed
INF_RAMP_S = 2.0      # seconds to speed up
OUTER_BAND = 0.72      # grabbing outside this fraction of the ring radius turns the outer ring
WINDUP_STEPS = 1.0    # how many letters the wind-up goes back


class RingWidget(QWidget):
    keyChanged = Signal(int)
    infiniteChanged = Signal(bool)  # the endless spin started / stopped
    moved = Signal()  # the ring moved or settled (letters at the marker may have changed)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(260, 260)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip("Drag the inside ring (or the big outside letters) in a circle to pick your Secret Key")
        self._pos = 0.0  # inner ring position in letter steps (unwrapped while dragging)
        self._key = 0
        self._dragging = False
        self._drag_outer = False
        self._spinning = False
        self._quiet = False
        self._q = 0.0  # outer ring position in letter steps (only moves during Spin/Reset)
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(SNAP_MS)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._on_anim)
        self._anim.finished.connect(self._on_anim_done)
        self._qanim = QVariantAnimation(self)  # outer ring going home on Reset
        self._qanim.setDuration(SNAP_MS)
        self._qanim.setEasingCurve(QEasingCurve.OutCubic)
        self._qanim.valueChanged.connect(self._on_qanim)
        self._qanim.finished.connect(self._on_anim_done)
        self._inf = False
        self._itimer = QTimer(self)  # drives the endless spin
        self._itimer.setInterval(16)
        self._itimer.timeout.connect(self._on_infinite)
        self._sanim = QVariantAnimation(self)  # progress 0..1 for the spin
        self._sanim.setStartValue(0.0)
        self._sanim.setEndValue(1.0)
        self._sanim.setDuration(SPIN_MS)
        self._sanim.valueChanged.connect(self._on_spin)
        self._sanim.finished.connect(self._on_anim_done)
        _snd()  # load the sounds up front

    # ---- public API -------------------------------------------------------
    def key(self) -> int:
        return self._key

    def setKey(self, key: int, animate: bool = True, quiet: bool = False):
        key %= N
        if not animate:
            self._stop_anims()
            self._end_spin()
            self._q = float(round(self._q))
            self._pos = self._q + key
            self._set_key(key)
            self._refresh()
            return
        # shortest way round (the key is the inner ring's position relative to the outer ring)
        diff = (round(self._q) + key - self._pos + N / 2) % N - N / 2
        self._animate_to(self._pos + diff, quiet)

    def step(self, n: int):
        """Move n letters (positive = raise the key)."""
        base = round(self._anim.endValue()) if self._anim.state() == QVariantAnimation.Running and not self._spinning else round(self._pos)
        self._animate_to(base + n)

    def render_image(self, size: int) -> QImage:
        img = QImage(size, size, QImage.Format_ARGB32)
        img.fill(Qt.white)
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        self._paint_ring(p, QRectF(0, 0, size, size), self._pos, with_glow=False, outer_deg=self._outer_deg(),
                         logo=self._show_logo())
        p.end()
        return img

    # ---- internals --------------------------------------------------------
    def _refresh(self):
        self.update()
        self.moved.emit()

    def letters(self):
        """(outer letter, inner letter) currently lined up at the 12 o'clock marker."""
        o = int(round(-TURN_SIGN * self._q)) % N
        i = int(round(-TURN_SIGN * self._pos)) % N
        return ALPHABET[o], ALPHABET[i]

    def _is_moving(self) -> bool:
        return (self._dragging or self._spinning or self._inf or self._anim.state() != QVariantAnimation.Stopped
                or self._qanim.state() != QVariantAnimation.Stopped or self._sanim.state() != QVariantAnimation.Stopped)

    def _show_logo(self) -> bool:
        """The logo replaces "TAG CYPHER" only when the key reads C -> F and the wheel has stopped."""
        return self.letters() == LOGO_KEY and not self._is_moving()

    def _rel(self) -> int:
        """The Secret Key: how far the inner ring is turned relative to the outer ring."""
        return int(round(self._pos - self._q)) % N

    def _outer_deg(self) -> float:
        return TURN_SIGN * self._q * STEP

    def _set_key(self, key: int):
        if key != self._key:
            self._key = key
            self.keyChanged.emit(key)

    def _tick(self, key: int):
        if key != self._key and not self._spinning and not self._quiet:
            play_click()
        self._set_key(key)

    def spin(self):
        """Spin for SPIN_MS: a slow wind-up backwards first, then a fast spin that slows onto a random letter."""
        self._stop_anims()
        self._spinning = True
        play_spin()
        self._spin_start = round(self._pos)
        self._q = float(round(self._q))
        self._q_start = self._q
        sign = random.choice((-1, 1))  # either direction
        self._spin_dist = sign * (random.randint(3, 5) * N + random.randint(0, N - 1))
        # the outer ring goes the other way and also lands on a random letter
        self._q_dist = -sign * (random.randint(*OUTER_TURNS) * N + random.randint(0, N - 1))
        self._sanim.start()

    def _on_spin(self, t):
        split = WINDUP_MS / SPIN_MS
        back = WINDUP_STEPS / abs(self._spin_dist)  # wind-up as a fraction of the main travel
        if t < split:
            f = -back * (1 - math.cos(math.pi * t / split)) / 2
        else:
            v = (t - split) / (1 - split)
            f = -back + (1 + back) * (1 - (1 - v) ** 4)  # fast start, slows to a stop
        self._pos = self._spin_start + self._spin_dist * f
        o = max(0.0, (t * SPIN_MS - OUTER_DELAY_MS) / (SPIN_MS - OUTER_DELAY_MS))
        o = 1 - (1 - o) ** 4  # same slow-down as the inner ring, so both stop together
        self._q = self._q_start + self._q_dist * o
        self._tick(self._rel())
        self._refresh()

    def infinite(self):
        """Endless spin: like Spin (wind-up, outer ring joins 1.33s later going the other way) but it never stops by itself."""
        if self._inf:
            self.stopInfinite()
            return
        self._stop_anims()
        self._end_spin()
        self._spinning = True
        play_spin(loop=True)
        self._i_start = round(self._pos)
        self._q = float(round(self._q))
        self._iq_start = self._q
        self._i_sign = random.choice((-1, 1))
        self._i_t0 = time.monotonic()
        self._inf = True
        self._itimer.start()
        self.infiniteChanged.emit(True)

    @staticmethod
    def _ramp(tau: float) -> float:
        """Distance (letters) travelled after tau seconds: speeds up, then constant speed."""
        if tau <= 0:
            return 0.0
        if tau < INF_RAMP_S:
            return INF_SPEED * tau * tau / (2 * INF_RAMP_S)
        return INF_SPEED * (tau - INF_RAMP_S / 2)

    def _on_infinite(self):
        t = time.monotonic() - self._i_t0
        w = WINDUP_MS / 1000
        if t < w:
            back = -WINDUP_STEPS * (1 - math.cos(math.pi * t / w)) / 2
        else:
            back = -WINDUP_STEPS + self._ramp(t - w)
        self._pos = self._i_start + self._i_sign * back
        self._q = self._iq_start - self._i_sign * self._ramp(t - OUTER_DELAY_MS / 1000)
        self._tick(self._rel())
        self._refresh()

    def stopInfinite(self):
        """Stop the endless spin and snap both rings onto the nearest letters."""
        if not self._inf:
            return
        self._halt_infinite()
        self._end_spin()
        self._quiet = False
        p0, q0 = self._pos, self._q
        pt, qt = round(p0), round(q0)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.setDuration(SNAP_MS)
        self._anim.setStartValue(float(p0))
        self._anim.setEndValue(float(pt))
        self._qanim.setStartValue(float(q0))
        self._qanim.setEndValue(float(qt))
        self._anim.start()
        self._qanim.start()

    def _halt_infinite(self):
        if self._inf:
            self._inf = False
            self._itimer.stop()
            self.infiniteChanged.emit(False)

    def _stop_anims(self):
        self._halt_infinite()
        self._anim.stop()
        self._qanim.stop()
        self._sanim.stop()

    def reset(self):
        play_blink()
        # the outer ring goes back to its home position too
        self._stop_anims()
        self._end_spin()
        q0 = round(self._q)
        self._q = float(q0)
        home = round(q0 / N) * N
        diff = (home - self._pos + N / 2) % N - N / 2
        self._animate_to(self._pos + diff, quiet=True)  # blink instead of click sounds for Reset
        if home != q0:
            self._qanim.setStartValue(float(q0))
            self._qanim.setEndValue(float(home))
            self._qanim.start()

    def randomKey(self):
        """Pick a random outer letter and a random key (so a random inner letter too)."""
        play_boing()
        self._stop_anims()
        self._end_spin()
        q0 = round(self._q)
        self._q = float(q0)
        new_q = q0 + random.randint(-N // 2, N // 2)
        k = random.choice([x for x in range(N) if x != self._key])
        diff = (new_q + k - self._pos + N / 2) % N - N / 2
        self._animate_to(self._pos + diff, quiet=True)  # boing instead of click sounds for the ? button
        if new_q != q0:
            self._qanim.setStartValue(float(q0))
            self._qanim.setEndValue(float(new_q))
            self._qanim.start()

    def _move_outer_to(self, target: int):
        """Snap/animate the outer ring onto a letter."""
        self._stop_anims()
        self._end_spin()
        self._quiet = False
        if abs(target - self._q) < 1e-6:
            self._on_anim_done()
            return
        self._qanim.setStartValue(float(self._q))
        self._qanim.setEndValue(float(target))
        self._qanim.start()

    def _animate_to(self, target: float, quiet: bool = False):
        self._stop_anims()
        self._end_spin()
        self._q = float(round(self._q))
        self._quiet = quiet
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.setDuration(SNAP_MS)
        self._anim.setStartValue(float(self._pos))
        self._anim.setEndValue(float(target))
        if abs(target - self._pos) < 1e-6:
            self._pos = float(target) % N
            self._set_key(self._rel())
            self._refresh()
            return
        self._anim.start()

    def _on_anim(self, v):
        self._pos = float(v)
        self._tick(self._rel())
        self._refresh()

    def _on_qanim(self, v):
        self._q = float(v)
        self._tick(self._rel())
        self._refresh()

    def _end_spin(self):
        if self._spinning:
            self._spinning = False
            stop_sound()

    def _on_anim_done(self):
        self._end_spin()
        self._pos = round(self._pos) % N
        self._q = round(self._q) % N
        self._set_key(self._rel())
        self._refresh()

    def _geometry(self):
        side = min(self.width(), self.height())
        c = QPointF(self.width() / 2, self.height() / 2)
        return c, side / 2

    def _angle_at(self, pt) -> float:
        c, _ = self._geometry()
        return math.degrees(math.atan2(pt.y() - c.y(), pt.x() - c.x()))

    # ---- input ------------------------------------------------------------
    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        c, R = self._geometry()
        d = e.position() - c
        if math.hypot(d.x(), d.y()) > R * 1.05:
            return
        self.setFocus()
        if self._inf:
            self.stopInfinite()  # a click on the wheel just stops the endless spin
            return
        self._stop_anims()
        self._end_spin()
        self._q = float(round(self._q))
        self._quiet = False
        self._dragging = True
        # grabbing the outer band (the big letters) turns the outer ring, anywhere inside turns the inner ring
        self._drag_outer = math.hypot(d.x(), d.y()) > R * 0.93 * OUTER_BAND
        self._last_angle = self._angle_at(e.position())
        self._total = 0.0
        self._grab_pos = self._q if self._drag_outer else self._pos
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if not self._dragging:
            return
        a = self._angle_at(e.position())
        diff = (a - self._last_angle + 180) % 360 - 180  # wrap to -180..180
        self._last_angle = a
        self._total += diff
        moved = self._grab_pos + TURN_SIGN * self._total / STEP
        if self._drag_outer:
            self._q = moved
        else:
            self._pos = moved
        self._tick(self._rel())
        self._refresh()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or not self._dragging:
            return
        self._dragging = False
        self.setCursor(Qt.OpenHandCursor)
        if self._drag_outer:
            self._move_outer_to(round(self._q))
        else:
            self._animate_to(round(self._pos))

    def wheelEvent(self, e):
        dy = e.angleDelta().y()
        if dy:
            c, R = self._geometry()
            d = e.position() - c
            n = 1 if dy > 0 else -1
            if math.hypot(d.x(), d.y()) > R * 0.93 * OUTER_BAND:
                self._move_outer_to(round(self._q) + n)  # wheel over the outer letters turns the outer ring
            else:
                self.step(n)
        e.accept()

    def keyPressEvent(self, e):
        # Right = turn clockwise, Left = turn counter-clockwise
        if e.key() == Qt.Key_Right:
            self.step(TURN_SIGN)
        elif e.key() == Qt.Key_Left:
            self.step(-TURN_SIGN)
        else:
            super().keyPressEvent(e)

    # ---- painting ---------------------------------------------------------
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        c, R = self._geometry()
        self._paint_ring(p, QRectF(c.x() - R, c.y() - R, 2 * R, 2 * R), self._pos, with_glow=True,
                         outer_deg=self._outer_deg(), logo=self._show_logo())

    def _paint_ring(self, p: QPainter, rect: QRectF, pos: float, with_glow: bool, outer_deg: float = 0.0, logo: bool = False):
        full = rect.width() / 2
        R = full * 0.93
        p.save()
        p.translate(rect.center())

        r_outer, r_split, r_hub = R, R * 0.72, R * 0.44

        # outer band
        p.setPen(QPen(PURPLE_DIM, max(1.5, R * 0.012)))
        p.setBrush(BLACK)
        p.drawEllipse(QPointF(0, 0), r_outer, r_outer)

        # inner band (rotates)
        p.save()
        p.rotate(TURN_SIGN * pos * STEP)
        p.setPen(QPen(PURPLE_DIM, max(1.5, R * 0.012)))
        p.setBrush(BLACK_INNER)
        p.drawEllipse(QPointF(0, 0), r_split - R * 0.015, r_split - R * 0.015)
        self._draw_letters(p, R * 0.58, R * 0.105)
        p.restore()

        # hub
        p.setPen(QPen(PURPLE_DIM, max(1.5, R * 0.012)))
        p.setBrush(BLACK)
        p.drawEllipse(QPointF(0, 0), r_hub, r_hub)
        pm = logo_pixmap() if logo else None
        if pm is not None and not pm.isNull():
            # logo masked to the hub circle (white picture background, clean edge)
            inner = r_hub - max(1.5, R * 0.012) / 2
            clip = QPainterPath()
            clip.addEllipse(QPointF(0, 0), inner, inner)
            p.save()
            p.setClipPath(clip)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            p.fillRect(QRectF(-r_hub, -r_hub, 2 * r_hub, 2 * r_hub), QColor("#ffffff"))
            side = 2 * r_hub * LOGO_SCALE
            p.drawPixmap(QRectF(-side / 2, -side / 2, side, side), pm, QRectF(pm.rect()))
            p.restore()
        else:
            p.setPen(PURPLE)
            f = QFont("Segoe UI", 10, QFont.Black)
            f.setPixelSize(max(8, int(R * 0.16)))
            p.setFont(f)
            p.drawText(QRectF(-r_hub, -r_hub, 2 * r_hub, 2 * r_hub), Qt.AlignCenter, "TAG\nCYPHER")

        # outer letters (fixed, ~30% bigger than the inner ones)
        p.save()
        p.rotate(outer_deg)
        self._draw_letters(p, R * 0.86, R * 0.15)
        p.restore()

        # fixed marker at 12 o'clock
        p.setPen(Qt.NoPen)
        if with_glow:
            g = QRadialGradient(QPointF(0, -R * 1.03), R * 0.12)
            g.setColorAt(0, theme.qcolor("#b44cff", 0.55))
            g.setColorAt(1, theme.qcolor("#b44cff", 0.0))
            p.setBrush(g)
            p.drawEllipse(QPointF(0, -R * 1.03), R * 0.12, R * 0.12)
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(PURPLE, 1.5))
        tri = QPolygonF([QPointF(-R * 0.045, -R * 1.075),
                         QPointF(R * 0.045, -R * 1.075),
                         QPointF(0, -R * 0.985)])
        p.drawPolygon(tri)
        p.restore()

    def _draw_letters(self, p: QPainter, radius: float, px: float):
        f = QFont("Arial Black", 10, QFont.Black)
        f.setBold(True)
        f.setPixelSize(max(6, int(px)))
        p.setFont(f)
        p.setPen(PURPLE)
        box = px * 1.6
        for i, ch in enumerate(ALPHABET):
            p.save()
            p.rotate(i * STEP)
            p.translate(0, -radius)
            p.drawText(QRectF(-box / 2, -box / 2, box, box), Qt.AlignCenter, ch)
            p.restore()
