from PyQt6.QtWidgets import QPushButton

class ValveButton(QPushButton):
    def __init__(self, row, col):
        super().__init__()
        self.row = row
        self.col = col
        self.setFixedSize(50, 50)
        self.setStyleSheet("background-color: grey;")
        self.setCheckable(False)
        self.paths = set()
