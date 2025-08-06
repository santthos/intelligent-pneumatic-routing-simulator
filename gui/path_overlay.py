from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QPen
from PyQt6.QtCore import Qt

class PathOverlay(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.paths = []  # List of (path_id, path_points, color)

    def add_path(self, path_id, path_points, color):
        self.paths.append((path_id, path_points, color))
        self.update()

    def remove_path(self, path_id):
        self.paths = [p for p in self.paths if p[0] != path_id]
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        for _, path_points, color in self.paths:
            if len(path_points) < 2:
                continue
            pen = QPen(color, 3)
            painter.setPen(pen)
            for i in range(len(path_points) - 1):
                painter.drawLine(path_points[i], path_points[i + 1])
