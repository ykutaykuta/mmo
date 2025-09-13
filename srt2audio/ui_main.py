import sys
from pathlib import Path

sys.path.append(Path(__file__).parent.parent.resolve().__str__())

from PyQt6.QtCore import QRect
from PyQt6.QtWidgets import QWidget, QApplication, QMainWindow, QPushButton, QTextEdit, QComboBox, QFrame, QStackedWidget

from common import YTreeWidget


class UiMain(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.resize(1280, 720)
        self.setAutoFillBackground(True)
        self.treeview_input = YTreeWidget(parent=self)
        self.treeview_input.setGeometry(QRect(10, 60, 750, 490))
        self.treeview_input.setObjectName("treeview_input")
        self.treeview_input.header().hide()
        self.treeview_input.setColumnCount(2)
        self.treeview_input.setColumnWidth(0, 645)
        self.btn_add_folder = QPushButton(parent=self)
        self.btn_add_folder.setGeometry(QRect(130, 20, 100, 30))
        self.txt_output = QTextEdit(parent=self)
        self.txt_output.setGeometry(QRect(10, 640, 750, 50))
        self.txt_output.setObjectName("txt_output")
        self.btn_output = QPushButton(parent=self)
        self.btn_output.setGeometry(QRect(10, 600, 150, 30))
        self.btn_output.setObjectName("btn_output")
        self.cbb_tts = QComboBox(parent=self)
        self.cbb_tts.setGeometry(QRect(800, 20, 150, 30))
        self.cbb_tts.setStyleSheet("QComboBox {\n"
                                   "    padding-left: 10px;\n"
                                   "}\n"
                                   "QComboBox QAbstractItemView {\n"
                                   "    padding-left: 10px;\n"
                                   "}")
        self.cbb_tts.setObjectName("cbb_tts")
        self.txt_log = QTextEdit(parent=self)
        self.txt_log.setGeometry(QRect(800, 310, 470, 330))
        self.txt_log.setObjectName("txt_log")
        self.btn_clear_log = QPushButton(parent=self)
        self.btn_clear_log.setGeometry(QRect(800, 270, 100, 30))
        self.btn_clear_log.setObjectName("btn_clear_log")
        self.btn_process = QPushButton(parent=self)
        self.btn_process.setGeometry(QRect(890, 660, 300, 30))
        self.btn_process.setObjectName("btn_process")
        self.btn_add_file = QPushButton(parent=self)
        self.btn_add_file.setGeometry(QRect(10, 20, 100, 30))
        self.btn_add_file.setObjectName("btn_add_file")
        self.line = QFrame(parent=self)
        self.line.setGeometry(QRect(755, 19, 50, 670))
        self.line.setLineWidth(1)
        self.line.setFrameShape(QFrame.Shape.VLine)
        self.line.setFrameShadow(QFrame.Shadow.Sunken)
        self.line.setObjectName("line")
        self.line_2 = QFrame(parent=self)
        self.line_2.setGeometry(QRect(10, 560, 750, 30))
        self.line_2.setLineWidth(1)
        self.line_2.setFrameShape(QFrame.Shape.HLine)
        self.line_2.setFrameShadow(QFrame.Shadow.Sunken)
        self.line_2.setObjectName("line_2")
        self.stk_tts = QStackedWidget(parent=self)
        self.stk_tts.setGeometry(QRect(800, 60, 470, 150))
        self.stk_tts.setStyleSheet("QStackedWidget {\n"
                                   "    border: 2px solid gray;\n"
                                   "    border-radius: 1px;\n"
                                   "}")
        self.stk_tts.setObjectName("stk_tts")
        self.btn_setup = QPushButton(text="Setup", parent=self)
        self.btn_setup.setGeometry(QRect(1170, 220, 100, 30))
        self.btn_add_folder.setText("Add folder")
        self.btn_output.setText("Select output folder")
        self.cbb_tts.setPlaceholderText("Select TTS type")
        self.btn_clear_log.setText("Clear log")
        self.btn_process.setText("Process")
        self.btn_add_file.setText("Add file")

        self.cbb_tts.currentIndexChanged.connect(self.stk_tts.setCurrentIndex)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    main = QMainWindow()
    main.setCentralWidget(UiMain())
    main.show()
    sys.exit(app.exec())
