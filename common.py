from __future__ import annotations

import base64
import binascii
import hashlib
import logging
import platform
import subprocess
import time
import uuid
from collections.abc import Callable
from enum import IntEnum
from logging.handlers import TimedRotatingFileHandler
from os import PathLike
from pathlib import Path
from typing import List, Tuple

import av
import srt
from Crypto.PublicKey import ECC
from Crypto.Signature import eddsa
from PyQt6.QtCore import Qt, QEvent, QThread, QObject, QPoint, QStandardPaths
from PyQt6.QtGui import QFont, QIcon, QPainter
from PyQt6.QtWidgets import QTreeWidget, QFileDialog, QTreeWidgetItem, QLabel, QVBoxLayout, QDialog, \
    QProgressBar, QPushButton, QSlider, QStyle

curr_dir = Path(__file__).parent.resolve()
os_name = platform.system().lower()

# Create logger
logger = logging.getLogger("logger")
logger.setLevel(logging.DEBUG)

# === Console Handler ===
console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
console_handler.setFormatter(console_formatter)

# === Timed Rotating File Handler ===
log_dir = curr_dir.joinpath("log")
log_dir.mkdir(exist_ok=True)
log_file = log_dir.joinpath("app.log")

file_handler = TimedRotatingFileHandler(
    filename=log_file,
    when="H",  # Rotate every hour
    interval=1,
    backupCount=72,  # Keep up to 72 hourly logs (3 days)
    encoding="utf-8",
    utc=False  # Use local time
)
file_handler.setLevel(logging.DEBUG)
file_formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
file_handler.setFormatter(file_formatter)

# Add both handlers
logger.addHandler(console_handler)
logger.addHandler(file_handler)

file_dialog_start_in = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
DEFAULT_DATETIME_FORMAT = "%Y-%b-%d %H:%M:%S"


def do_cmd(cmd: str) -> Tuple[int, str]:
    out = ""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, shell=True)
    while True:
        line = p.stdout.readline()
        if line == '' and p.poll() is not None:
            break
        out += line
    rc = p.poll()
    return rc, out


def do_cmd_in_powershell(cmd: str) -> Tuple[int, str]:
    out = ""
    ps_file = Path.cwd().joinpath("ps.ps1")
    with open(str(ps_file), "w", encoding="utf-8") as f:
        f.write("& " + cmd)
    p = subprocess.Popen(
        ["powershell.exe", "-file", str(ps_file)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        universal_newlines=True, shell=True
    )
    while True:
        line = p.stdout.readline()
        if line == '' and p.poll() is not None:
            break
        out += line
    ps_file.unlink(missing_ok=True)
    rc = p.poll()
    return rc, out


def get_system_identifier() -> str:
    return uuid.getnode().__str__()


def create_file_path(dir_path: Path, file_name: str) -> Path:
    ret = dir_path.joinpath(file_name)
    idx = 1
    stem = ret.stem
    suffix = ret.suffix
    while ret.exists():
        ret = dir_path.joinpath(f"{stem}_{idx}{suffix}")
        idx += 1
    return ret


def av_get_duration(file_path: PathLike[str]) -> float:
    with av.open(file_path) as container:
        ret = container.duration / 1e6
    return ret


def srt_get_duration(file_path: str) -> float:
    with open(file_path, "r") as f:
        data = f.read()
        subs: List[srt.Subtitle] = list(srt.parse(data))
        ret = subs[-1].end.total_seconds()
    return ret


def gen_file_path(parent_dir: Path, file_ext: str) -> Path:
    time.sleep(0.1)
    file_name = str(time.time_ns()) + file_ext
    file_path = parent_dir.joinpath(file_name)
    return file_path


def dialog_open_folder() -> List[str]:
    global file_dialog_start_in
    ret = []
    dialog = QFileDialog()
    dialog.setWindowTitle("Select Folders")
    dialog.setFileMode(QFileDialog.FileMode.Directory)
    dialog.setDirectory(file_dialog_start_in)
    if dialog.exec():
        ret = dialog.selectedFiles()
    file_dialog_start_in = dialog.directory()
    return ret


def dialog_open_file(mine_type: str = None, fil: str = None, multi_sel: bool = False) -> List[str]:
    global file_dialog_start_in
    ret = []
    dialog = QFileDialog()
    dialog.setWindowTitle("Select Files")
    if multi_sel:
        dialog.setFileMode(QFileDialog.FileMode.ExistingFiles)
    else:
        dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
    if fil is not None:
        dialog.setNameFilter(fil)
    if mine_type is not None:
        dialog.setMimeTypeFilters([mine_type])
    dialog.setDirectory(file_dialog_start_in)
    if dialog.exec():
        ret = dialog.selectedFiles()
    file_dialog_start_in = dialog.directory()
    return ret


def create_tree_widget_item(parent: QTreeWidget | QTreeWidgetItem, data: str, item_type: IntEnum = QTreeWidgetItem.ItemType.Type) -> QTreeWidgetItem:
    ret = QTreeWidgetItem(parent, [data, "Remove"], item_type)
    ret.setFont(1, QFont("", weight=QFont.Weight.Bold))
    ret.setForeground(1, Qt.GlobalColor.red)
    ret.setIcon(1, QIcon("assets/images/bin-64.png"))
    return ret


class YTreeWidget(QTreeWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._add_tree_line_stylesheet()
        self.setIndentation(20)  # Set the indentation to control the spacing between parent and child items

    def event(self, event):
        if event.type() == QEvent.Type.HoverMove:
            item = self.itemAt(event.oldPos())
            if item:
                column_under_cursor = self.columnAt(event.oldPos().x())
                if column_under_cursor == 1:
                    self.setCursor(Qt.CursorShape.PointingHandCursor)
                else:
                    self.unsetCursor()
        return super().event(event)

    def _add_tree_line_stylesheet(self):
        style = """
            QTreeWidget {
                background-color: WhiteSmoke;
            }

            QTreeWidget::item {
                border: 1px ridge Gray;
                background-color: White;
                height: 30px;
            }
            
            QTreeWidget::item:hover {
                background-color: silver;
            }
            
            QTreeWidget::item:selected {
                background-color: SteelBlue;
                color: white;
            }
            
            QTreeWidget::item:has-parent {
            }
        """
        self.setStyleSheet(style)


class ProgressDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)

        self.setFixedSize(400, 200)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint)
        self.setModal(True)

        self.layout = QVBoxLayout()
        self.label = QLabel()
        self.label.setWordWrap(True)
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("0%")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.__cancel_button_on_clicked)

        self.layout.addWidget(self.label)
        self.layout.addStretch(1)
        self.layout.addWidget(self.progress_bar)
        self.layout.addStretch(1)
        self.layout.addWidget(self.cancel_btn)
        self.layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setLayout(self.layout)

    def __cancel_button_on_clicked(self):
        self.progress_bar.setFormat("Cancelling...")

    def set_progress(self, value: int):
        if self.progress_bar.value() != value:
            self.progress_bar.setValue(value)
            self.progress_bar.setFormat(f"{value}%")
            self.update()

    def set_content(self, value: str):
        self.label.setText(value)


class WorkerThread(QThread):
    def __init__(self, func: Callable, args=(), parent=None):
        super().__init__(parent)
        self._func = func
        self._args = args

    def run(self):
        if self._func is not None:
            self._func(*self._args)


class YSlider(QSlider):
    def __init__(self, min_val: int, max_val: int, step_val: int, title: str = "title", width: int = 400, height: int = 50, parent: QObject = None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setFixedSize(width, height)
        self.setRange(min_val, max_val)
        self.setTickPosition(QSlider.TickPosition.NoTicks)
        self.setTickInterval(step_val)
        self.setValue(max_val)
        self.values = [str(ele / 10) for ele in range(min_val, max_val + 1, step_val)]
        self.margin = 10
        self.title = title
        css = f"""
        QSlider::groove:horizontal {{
            border: 1px solid DimGray;
            height: {self.height() // 5}px;
            width: {self.width() - self.margin * 2}px;
            background: LightGray;
            margin: 0px;
            border-radius: {self.height() // 10}px;
        }}
        QSlider::handle:horizontal {{
            background: DodgerBlue;
            border: 1px solid DarkBlue;
            width: {self.height() // 5}px;
            height: {self.height() // 5}px;
            border-radius: {self.height() // 10}px;
        }}
        """
        self.setStyleSheet(css)

    def get_value(self) -> float:
        val = self.value()
        return val / 10

    def mousePressEvent(self, ev):
        super().mouseMoveEvent(ev)
        if ev.button() == Qt.MouseButton.LeftButton:
            x = ev.pos().x()
            value = self.minimum() + x / self.width() * (self.maximum() - self.minimum())
            self.setValue(round(value))

    def mouseMoveEvent(self, ev):
        super().mouseMoveEvent(ev)
        x = ev.pos().x()
        value = self.minimum() + x / self.width() * (self.maximum() - self.minimum())
        self.setValue(round(value))

    def mouseReleaseEvent(self, ev):
        super().mouseMoveEvent(ev)
        if ev.button() == Qt.MouseButton.LeftButton:
            x = ev.pos().x()
            value = self.minimum() + x / self.width() * (self.maximum() - self.minimum())
            self.setValue(round(value))

    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        s = self.fontMetrics().size(Qt.TextFlag.TextSingleLine, self.title)
        w, h = s.width(), s.height()
        painter.drawText(QPoint((self.width() - w) // 2, self.height()), self.title)
        for idx, val in enumerate(self.values):
            s = self.fontMetrics().size(Qt.TextFlag.TextSingleLine, val)
            w, h = s.width(), s.height()
            pos = self.margin + QStyle.sliderPositionFromValue(self.minimum(), self.maximum(), idx, self.width() - self.margin * 2)
            painter.drawText(QPoint(pos - w // 2, h), val)


def ed25519_verify_message(key_str: str, origin_msg: str, signed_msg: str) -> bool:
    """
    verify the signature
    :param key_str: string of public key in PEM format
    :param origin_msg: origin message string
    :param signed_msg: signed message string stored in base64
    :return: true or false
    """
    try:
        key = ECC.import_key(encoded=key_str, curve_name="ed25519")
        verifier = eddsa.new(key, mode="rfc8032")
        origin_bytes = hashlib.sha512(origin_msg.encode("utf-8"))
        signed_bytes = base64.b64decode(signed_msg)
        verifier.verify(origin_bytes.digest(), signed_bytes)
        return True
    except binascii.Error:
        return False
    except TypeError:
        return False
    except ValueError:
        return False
