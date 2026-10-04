"""TAG Cypher - a digital twin of the shift-cipher ring."""
import json
import os
import sys
from html import escape
from urllib.parse import quote

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QUrl
from PySide6.QtGui import QColor, QCursor, QDesktopServices, QFont, QGuiApplication, QIcon, QPainter, QPen, QPixmap
from PySide6.QtPrintSupport import QPrintDialog, QPrinter
from PySide6.QtGui import QTextDocument
from PySide6.QtCore import QSizeF
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QColorDialog, QFrame, QHBoxLayout, QLabel, QMessageBox,
    QPlainTextEdit, QPushButton, QSplitter, QTextEdit, QToolButton, QToolTip, QVBoxLayout, QWidget,
)

from cipher import decrypt, encrypt
from note_editor import NoteEditor
from preview import PreviewDialog
import ring_widget
import theme
from ring_widget import RingWidget

MAILTO_LIMIT = 1800
SUBJECT = "TAG Cypher secret message"

STYLE = """
QWidget { background: #14101c; color: #e9d8ff; font-family: 'Segoe UI'; font-size: 13pt; }
QLabel#heading { font-size: 15pt; font-weight: 700; color: #c98bff; }
QTextEdit { background: #0b0910; color: #d9b3ff; border: 2px solid #8a3fc4; border-radius: 12px; padding: 8px;
            font-size: 16pt; font-weight: 600; selection-background-color: #b44cff; selection-color: white; }
QTextEdit:focus { border-color: #d28bff; }
QToolButton#nt { background: #3a2060; color: white; border: none; border-radius: 8px; padding: 0; }
QToolButton#nt:hover { background: #55308a; }
QToolButton#nt:checked { background: #d28bff; color: #1a0b2e; }
QFontComboBox, QSpinBox { background: #0b0910; color: #e9d8ff; border: 2px solid #8a3fc4; border-radius: 8px; padding: 0 6px; font-size: 10pt; }
QFrame#keybox { background: #2a1646; border: 2px solid #b44cff; border-radius: 14px; }
QLabel#key { font-size: 24pt; font-weight: 800; color: #ffffff; background: transparent; border: none; padding: 8px 0; }
QToolButton#copykey { background: transparent; border: none; border-radius: 8px; padding: 4px; }
QToolButton#copykey:hover { background: #55308a; }
QPlainTextEdit { background: #0b0910; color: #d9b3ff; border: 2px solid #8a3fc4;
                 border-radius: 12px; padding: 8px; font-size: 16pt; font-weight: 600;
                 selection-background-color: #b44cff; selection-color: white; }
QPlainTextEdit:focus { border-color: #d28bff; }
QPushButton { background: #7b2fd0; color: white; border: none; border-radius: 12px;
              padding: 10px 18px; font-size: 14pt; font-weight: 700; }
QPushButton:hover { background: #9a4cf0; }
QPushButton:pressed { background: #5d1fa8; }
QPushButton:checked { background: #d28bff; color: #1a0b2e; }
QPushButton#arrow { font-size: 22pt; padding: 6px 26px; }
QPushButton#action { padding: 0 12px; font-size: 11pt; min-height: 42px; max-height: 42px; }
QPushButton#small { padding: 6px 14px; font-size: 12pt; background: #3a2060; }
QPushButton#small:hover { background: #55308a; }
QCheckBox { font-size: 12pt; spacing: 8px; }
QCheckBox::indicator { width: 20px; height: 20px; border: 2px solid #b44cff; border-radius: 5px; background: #0b0910; }
QCheckBox::indicator:checked { background: #b44cff; }
QSplitter::handle { background: #2a1646; width: 6px; }
QToolTip { background: #2a1646; color: white; border: 1px solid #b44cff; font-size: 12pt; }
"""


def copy_icon() -> QIcon:
    """Two overlapping pages, drawn in code."""
    pm = QPixmap(56, 56)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(theme.qcolor("#e9d8ff"), 4)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(QRectF(20, 20, 28, 30), 5, 5)
    p.setBrush(theme.qcolor("#2a1646"))
    p.drawRoundedRect(QRectF(8, 6, 28, 30), 5, 5)
    p.end()
    return QIcon(pm)


def speaker_icon(muted: bool) -> QIcon:
    """A speaker with sound waves (sound on) or a cross (muted), drawn in code."""
    pm = QPixmap(48, 48)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    white = QColor("#ffffff")
    p.setPen(Qt.NoPen)
    p.setBrush(white)
    p.drawPolygon([QPointF(6, 19), QPointF(15, 19), QPointF(26, 9), QPointF(26, 39), QPointF(15, 29), QPointF(6, 29)])
    pen = QPen(white, 3.5)
    pen.setCapStyle(Qt.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    if muted:
        p.drawLine(33, 18, 44, 30)
        p.drawLine(44, 18, 33, 30)
    else:
        p.drawArc(QRectF(20, 14, 18, 20), -60 * 16, 120 * 16)
        p.drawArc(QRectF(17, 7, 28, 34), -60 * 16, 120 * 16)
    p.end()
    return QIcon(pm)


def resource(name: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def settings_path() -> str:
    return os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "TAGCypher", "settings.json")


def load_settings() -> dict:
    try:
        with open(settings_path(), encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_settings(data: dict):
    try:
        os.makedirs(os.path.dirname(settings_path()), exist_ok=True)
        with open(settings_path(), "w", encoding="utf-8") as f:
            json.dump(data, f)
    except OSError:
        pass


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TAG Cypher")
        self.setMinimumSize(900, 600)
        icon = resource("tag_cypher.ico")
        if os.path.exists(icon):
            self.setWindowIcon(QIcon(icon))
        s = self.settings = load_settings()

        self.ring = RingWidget()
        self.key_label = QLabel(alignment=Qt.AlignCenter)
        self.key_label.setObjectName("key")
        self.key_label.setToolTip("The Secret Key tells your friend how to turn their ring")
        copy_key = QToolButton()
        copy_key.setObjectName("copykey")
        copy_key.setIcon(copy_icon())
        self.copy_key_btn = copy_key
        copy_key.setIconSize(QSize(28, 28))
        copy_key.setCursor(Qt.PointingHandCursor)
        copy_key.setFocusPolicy(Qt.NoFocus)
        copy_key.setToolTip("Copy the Secret Key")
        copy_key.clicked.connect(self.copy_key)
        spacer = QWidget()
        spacer.setFixedWidth(40)
        spacer.setStyleSheet("background: transparent;")
        keybox = QFrame()
        keybox.setObjectName("keybox")
        kl = QHBoxLayout(keybox)
        kl.setContentsMargins(6, 0, 6, 0)
        kl.addWidget(spacer)
        kl.addWidget(self.key_label, 1)
        kl.addWidget(copy_key)

        # ---- right pane
        left_btn = QPushButton("◀")
        right_btn = QPushButton("▶")
        for b, tip in ((left_btn, "Turn the inside ring one letter to the left"),
                       (right_btn, "Turn the inside ring one letter to the right")):
            b.setObjectName("arrow")
            b.setToolTip(tip)
            b.setAutoDefault(False)
            b.setFocusPolicy(Qt.NoFocus)
        rand_btn = QPushButton("?")
        rand_btn.setObjectName("arrow")
        rand_btn.setToolTip("Pick a random Secret Key")
        rand_btn.setFocusPolicy(Qt.NoFocus)
        inf_btn = QPushButton("∞")
        inf_btn.setObjectName("arrow")
        inf_btn.setCheckable(True)
        inf_btn.setToolTip("Spin forever! Click the wheel to stop it")
        inf_btn.setFocusPolicy(Qt.NoFocus)
        spin_btn = QPushButton("Spin")
        spin_btn.setToolTip("Spin the ring and see where it lands!")
        spin_btn.setFocusPolicy(Qt.NoFocus)
        reset = QPushButton("Reset")
        reset.setToolTip("Put the ring back to key 0")
        reset.setFocusPolicy(Qt.NoFocus)
        top_row = QHBoxLayout()
        top_row.addStretch()
        for b in (rand_btn, spin_btn, inf_btn):
            top_row.addWidget(b)
        top_row.addStretch()
        row = QHBoxLayout()
        row.addStretch()
        for b in (left_btn, reset, right_btn):
            row.addWidget(b)
        row.addStretch()
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.addWidget(self.ring, 1)
        rl.addWidget(keybox)
        rl.addLayout(top_row)
        rl.addLayout(row)

        # ---- left pane
        self.mode_make = QPushButton("Encrypt")
        self.mode_crack = QPushButton("Decrypt")
        self.mode_make.setToolTip("Turn your message into a secret code")
        self.mode_crack.setToolTip("Paste a secret code to read the message")
        for b in (self.mode_make, self.mode_crack):
            b.setCheckable(True)
            b.setFocusPolicy(Qt.NoFocus)
        self.mode_make.setChecked(True)
        grp = QButtonGroup(self)
        grp.setExclusive(True)
        grp.addButton(self.mode_make)
        grp.addButton(self.mode_crack)
        modes = QHBoxLayout()
        modes.addWidget(self.mode_make)
        modes.addWidget(self.mode_crack)

        self.in_label = QLabel(objectName="heading")
        self.out_label = QLabel(objectName="heading")
        self.input = QPlainTextEdit()
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.input.setTabChangesFocus(True)
        self.copy_in = copy_in = QPushButton()
        self.copy_out = copy_out = QPushButton()
        for b in (copy_in, copy_out):
            b.setObjectName("small")
            b.setToolTip("Copy this text so you can paste it somewhere")
        paste_in = QPushButton("Paste")
        paste_in.setObjectName("small")
        paste_in.setToolTip("Paste text you copied (like a secret code from a friend)")
        paste_in.clicked.connect(lambda: (self.input.setFocus(), self.input.paste()))
        self.clear_in = clear_in = QPushButton("Clear")
        self.clear_out = clear_out = QPushButton("Clear")
        for b in (clear_in, clear_out):
            b.setObjectName("small")
            b.setToolTip("Erase just this box")
        copy_in.clicked.connect(lambda: self.copy(self.input.toPlainText()))
        copy_out.clicked.connect(lambda: self.copy(self.output.toPlainText()))

        email = QPushButton("Email")
        email.setToolTip("Send the secret code and key in an email")
        previewb = QPushButton("Preview")
        previewb.setToolTip("See your Secret Code on old paper, pick a font and color, and print it")
        printb = QPushButton("Print")
        printb.setToolTip("Print the secret code and key")
        self.print_plain = QCheckBox("Include my Secret Code?")
        self.print_plain.setToolTip("Also print the readable message on the page")
        previewb.clicked.connect(self.show_preview)
        email.clicked.connect(self.send_email)
        printb.clicked.connect(self.print_page)
        self.mute_btn = QPushButton()
        self.mute_btn.setToolTip("Turn sounds on or off")
        self.mute_btn.setFocusPolicy(Qt.NoFocus)
        copy_all = QPushButton("Copy Key && Code")
        copy_all.setToolTip("Copy the secret code and the Secret Key together, ready to paste into a message")
        copy_all.clicked.connect(self.copy_key_and_code)
        self.mute_btn.clicked.connect(lambda: self.set_muted(not ring_widget.MUTED))
        theme_btn = QPushButton("Theme")
        theme_btn.setToolTip("Change the main color of the whole app")
        theme_btn.setFocusPolicy(Qt.NoFocus)
        theme_btn.clicked.connect(self.pick_theme)
        for b in (previewb, self.mute_btn, theme_btn, copy_all):
            b.setObjectName("action")
        previewb.setFixedWidth(86)
        self.mute_btn.setFixedWidth(48)
        self.mute_btn.setIconSize(QSize(24, 24))
        theme_btn.setFixedWidth(76)
        # one top row: Encrypt / Decrypt, then Preview, sound, Theme and Copy Key & Code
        for b in (self.mode_make, self.mode_crack):
            b.setObjectName("action")
            b.setFixedWidth(88)
        modes.setSpacing(6)
        modes.addWidget(previewb)
        modes.addWidget(self.mute_btn)
        modes.addWidget(theme_btn)
        modes.addWidget(copy_all)
        modes.addStretch()

        left = QWidget()
        ll = QVBoxLayout(left)
        ll.addLayout(modes)
        h1 = QHBoxLayout()
        h1.addWidget(self.in_label, 1)
        h1.addWidget(clear_in)
        h1.addWidget(paste_in)
        h1.addWidget(copy_in)
        h2 = QHBoxLayout()
        h2.addWidget(self.out_label, 1)
        h2.addWidget(clear_out)
        h2.addWidget(copy_out)
        ll.addLayout(h1)
        ll.addWidget(self.input, 1)
        ll.addLayout(h2)
        ll.addWidget(self.output, 1)
        # Personal Note box: a small word processor (font, size, bold, italic, underline, colours, pictures...)
        self.note = NoteEditor()
        self.note.edit.setMinimumHeight(70)
        if s.get("note_html"):
            self.note.setHtml(s["note_html"])
        note_label = QLabel("Personal Note", objectName="heading")
        clear_note = QPushButton("Clear")
        copy_note = QPushButton()
        for b in (clear_note, copy_note):
            b.setObjectName("small")
        self.copy_icon_buttons = [copy_in, copy_out, copy_note]   # icon-only; re-drawn when the theme changes
        for b in self.copy_icon_buttons:
            b.setFixedWidth(46)
            b.setIconSize(QSize(20, 20))
            b.setIcon(copy_icon())
        clear_note.setToolTip("Erase just this box")
        copy_note.setToolTip("Copy this message with its fonts and colors")
        clear_note.clicked.connect(self.note.clear)
        copy_note.clicked.connect(self.note.copy_rich)
        h3 = QHBoxLayout()
        h3.addWidget(note_label, 1)
        h3.addWidget(clear_note)
        h3.addWidget(copy_note)
        ll.addLayout(h3)
        ll.addWidget(self.note, 1)

        split = QSplitter(Qt.Horizontal)
        split.addWidget(left)
        split.addWidget(right)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        split.setChildrenCollapsible(False)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.addWidget(split)

        # ---- wiring
        self.ring.keyChanged.connect(lambda _: self.refresh())
        self.ring.moved.connect(self.update_key_label)
        self.input.textChanged.connect(self.refresh)
        self.mode_make.toggled.connect(self.on_mode)
        left_btn.clicked.connect(lambda: self.ring.step(-1))
        right_btn.clicked.connect(lambda: self.ring.step(1))
        reset.clicked.connect(self.ring.reset)
        rand_btn.clicked.connect(self.ring.randomKey)
        spin_btn.clicked.connect(self.ring.spin)
        inf_btn.clicked.connect(self.ring.infinite)
        self.ring.infiniteChanged.connect(inf_btn.setChecked)
        clear_in.clicked.connect(self.input.clear)
        clear_out.clicked.connect(self.output.clear)

        w, h = s.get("width", 1100), s.get("height", 700)
        self.resize(max(900, int(w)), max(600, int(h)))
        self.ring.setKey(int(s.get("key", 0)), animate=False)
        self.set_muted(bool(s.get("muted", False)))
        self.on_mode()
        self.input.setFocus()

    # ---- helpers
    def cracking(self) -> bool:
        return self.mode_crack.isChecked()

    def key(self) -> int:
        return self.ring.key()

    def pick_theme(self):
        c = QColorDialog.getColor(QColor(theme.current()), self, "Theme Color")
        if c.isValid():
            self.apply_theme(c.name())

    def apply_theme(self, hex_color: str):
        """Re-tint the whole app (stylesheet, ring, icons) to the chosen colour."""
        self.settings["theme_color"] = theme.set_theme(hex_color)
        ring_widget.apply_theme()
        QApplication.instance().setStyleSheet(theme.style(STYLE))
        self.copy_key_btn.setIcon(copy_icon())
        for b in self.copy_icon_buttons:
            b.setIcon(copy_icon())
        self.ring.update()

    def set_muted(self, muted: bool):
        ring_widget.set_muted(muted)
        self.mute_btn.setIcon(speaker_icon(muted))
        self.mute_btn.setToolTip("Sound is off (click to turn on)" if muted else "Sound is on (click to mute)")
        self.settings["muted"] = muted

    def copy_key_and_code(self):
        code, _ = self.code_and_message()
        if not code.strip():
            self.info("Nothing to copy yet", "Type a message first, then press Copy Secret Key & Code.")
            return
        self.copy(code + "\n\n" + self.key_line())
        QToolTip.showText(QCursor.pos(), "Copied!", self)

    def on_mode(self):
        if self.cracking():
            self.in_label.setText("Secret Code (paste it here)")
            self.out_label.setText("Your Message")
            self.input.setPlaceholderText("Paste a secret code here…")
        else:
            self.in_label.setText("Your Message")
            self.out_label.setText("Secret Code")
            self.input.setPlaceholderText("Type your message here…")
        self.refresh()

    def refresh(self):
        k = self.key()
        self.update_key_label()
        text = self.input.toPlainText()
        self.output.setPlainText(decrypt(text, k) if self.cracking() else encrypt(text, k))

    def copy_key(self):
        self.copy(self.key_label.text())
        QToolTip.showText(QCursor.pos(), "Copied!", self)

    def update_key_label(self):
        o, i = self.ring.letters()
        self.key_label.setText(f"Secret Key: {o} → {i}")

    def code_and_message(self):
        """Return (secret code, readable message) regardless of mode."""
        a, b = self.input.toPlainText(), self.output.toPlainText()
        return (a, b) if self.cracking() else (b, a)

    def key_line(self) -> str:
        o, i = self.ring.letters()
        return f"Secret Key: {o} → {i} (turn your ring so {o} lines up with {i})"

    def copy(self, text: str):
        QGuiApplication.clipboard().setText(text)

    def info(self, title: str, text: str):
        box = QMessageBox(self)
        box.setWindowTitle(title)
        box.setText(text)
        box.setStyleSheet(theme.style(STYLE))
        box.exec()

    # ---- email
    def send_email(self):
        code, _ = self.code_and_message()
        if not code.strip():
            self.info("Nothing to send yet", "Type a message first, then press Email.")
            return
        body = f"{code}\n\n{self.key_line()}"
        url = f"mailto:?subject={quote(SUBJECT)}&body={quote(body.replace(chr(10), chr(13) + chr(10)))}"
        if len(url) > MAILTO_LIMIT or not QDesktopServices.openUrl(QUrl.fromEncoded(url.encode("ascii"))):
            self.copy(f"{SUBJECT}\n\n{body}")
            self.info("Copied!", "Your message is too long to put in an email automatically "
                                 "(or no email app was found).\n\nI copied it for you. "
                                 "Open your email and paste it in.")

    # ---- preview
    def show_preview(self):
        code, _ = self.code_and_message()
        if not code.strip():
            self.info("Nothing to preview yet", "Type a message first, then press Preview.")
            return
        dlg = PreviewDialog(self, code, self.key_line(), self.settings)
        dlg.exec()
        self.settings.update(dlg.choices())

    # ---- print
    def print_page(self):
        code, message = self.code_and_message()
        if not code.strip():
            self.info("Nothing to print yet", "Type a message first, then press Print.")
            return
        printer = QPrinter(QPrinter.HighResolution)
        if QPrintDialog(printer, self).exec() != QPrintDialog.Accepted:
            return
        self.render_page(printer)

    def render_page(self, printer):
        code, message = self.code_and_message()
        doc = QTextDocument()
        doc.setDefaultFont(QFont("Segoe UI", 16))
        page = printer.pageRect(QPrinter.Point)
        doc.setPageSize(QSizeF(page.width(), page.height()))
        doc.addResource(QTextDocument.ImageResource, QUrl("ring.png"), self.ring.render_image(600))

        def para(t):
            return escape(t).replace("\n", "<br>")

        html = (
            '<div align="center"><img src="ring.png" width="200" height="200"></div>'
            '<h1 align="center" style="color:#6b21a8">TAG Cypher Secret Message</h1>'
            f'<p style="font-size:26pt; font-family:Consolas,monospace; font-weight:bold">{para(code)}</p>'
            f'<p style="font-size:20pt; font-weight:bold; color:#6b21a8">{escape(self.key_line())}</p>'
        )
        if self.print_plain.isChecked():
            html += f'<hr><p style="font-size:14pt; color:#555">My message:</p><p style="font-size:18pt">{para(message)}</p>'
        doc.setHtml(html)
        doc.print_(printer)

    # ---- persistence
    def showEvent(self, e):
        super().showEvent(e)
        if not getattr(self, "_key_width_set", False):
            # Keep the Secret Key box one width for every letter pair, so the panes don't jiggle while the ring moves.
            self._key_width_set = True
            fm = self.key_label.fontMetrics()
            widest = max(fm.horizontalAdvance(f"Secret Key: {c} → {c}") for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ")
            self.key_label.setMinimumWidth(widest + 16)
            self.setMinimumWidth(max(self.minimumWidth(), self.minimumSizeHint().width()))

    def closeEvent(self, e):
        save_settings({**self.settings, "note_html": self.note.html(), "key": self.key(), "width": self.width(), "height": self.height()})
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("TAG Cypher")
    theme.set_theme(load_settings().get("theme_color", theme.DEFAULT_THEME))
    ring_widget.apply_theme()
    app.setStyleSheet(theme.style(STYLE))
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
