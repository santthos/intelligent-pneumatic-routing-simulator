from PyQt6.QtWidgets import QPushButton

class SelectButton(QPushButton):
    def __init__(self, text, coord):
        super().__init__(text)
        self.coord = coord
        self.setCheckable(True)
        self.setFixedSize(50, 30)
        self.current_path_color = None

    def update_color(self):
        if self.current_path_color:
            self.setStyleSheet(f"background-color: {self.current_path_color.name()};")
        else:
            self.setStyleSheet("")
