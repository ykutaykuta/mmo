import sys

from PyQt6.QtCore import QRect
from PyQt6.QtWidgets import QComboBox, QWidget, QApplication, QMainWindow


class UiGtts(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.resize(470, 150)
        self.cbb_lang = QComboBox(self)
        self.cbb_lang.setGeometry(QRect(50, 10, 150, 30))
        self.cbb_lang.setPlaceholderText("Select language")
        self.cbb_voice = QComboBox(self)
        self.cbb_voice.setGeometry(QRect(50, 80, 150, 30))
        self.cbb_voice.setPlaceholderText("Select voice")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    main = QMainWindow()
    main.setGeometry(QRect(800, 60, 470, 150))
    main.setCentralWidget(UiGtts())
    main.show()
    sys.exit(app.exec())
