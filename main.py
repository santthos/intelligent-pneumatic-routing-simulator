import sys
from PyQt6.QtWidgets import QApplication
from gui.smart_bank_gui import SmartBankGUI

if __name__ == "__main__":
    app = QApplication(sys.argv)
    gui = SmartBankGUI()
    gui.show()
    sys.exit(app.exec())
