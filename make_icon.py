"""Generate tag_cypher.ico from the ring drawing (run once)."""
import sys
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtCore import Qt, QRectF
from PySide6.QtWidgets import QApplication
from ring_widget import RingWidget

app = QApplication(sys.argv)
r = RingWidget()
r.setKey(3, animate=False)
img = r.render_image(256)
out = QImage(256, 256, QImage.Format_ARGB32)
out.fill(Qt.transparent)
p = QPainter(out)
p.setRenderHint(QPainter.Antialiasing)
from PySide6.QtGui import QPainterPath
path = QPainterPath(); path.addEllipse(QRectF(6, 6, 244, 244)); p.setClipPath(path)
p.drawImage(0, 0, img)
p.end()
print(out.save("tag_cypher.ico"))
