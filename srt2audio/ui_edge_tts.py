import sys

from PyQt6.QtCore import QRect
from PyQt6.QtWidgets import QComboBox, QWidget, QApplication, QMainWindow, QLineEdit


class UiEdgeTTS(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.resize(470, 150)
        self.cbb_lang = QComboBox(self)
        self.cbb_lang.setPlaceholderText("Select language")
        self.cbb_lang.setGeometry(QRect(20, 10, 150, 30))
        self.cbb_voice = QComboBox(self)
        self.cbb_voice.setPlaceholderText("Select voice")
        self.cbb_voice.setGeometry(QRect(300, 10, 150, 30))
        self.txt_url = QLineEdit(self)
        self.txt_url.setPlaceholderText("Enter API url")
        self.txt_url.setGeometry(QRect(20, 60, 431, 30))


if __name__ == "__main__":
    app = QApplication(sys.argv)
    main = QMainWindow()
    main.setGeometry(QRect(800, 60, 470, 150))
    main.setCentralWidget(UiEdgeTTS())
    main.show()
    sys.exit(app.exec())
