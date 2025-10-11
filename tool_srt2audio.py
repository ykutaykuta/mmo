from __future__ import annotations

import io
import math
import sys
import time
import uuid
from abc import ABC, abstractmethod, ABCMeta
from datetime import datetime
from enum import IntEnum
from pathlib import Path
from typing import List, Callable, Optional

import librosa
import numpy as np
import numpy.typing as npt
import pycountry
import requests
import soundfile as sf
import srt
from PyQt6.QtCore import QObject, pyqtSignal, QSettings, Qt
from PyQt6.QtWidgets import QApplication, QMessageBox, QMainWindow, QTreeWidgetItem, QTreeWidgetItemIterator, QComboBox, QInputDialog, QLayout
from gtts import gTTS, gTTSError
from pydub import AudioSegment
from srt import Subtitle

from common import dialog_open_file, WorkerThread, ProgressDialog, logger, \
    create_tree_widget_item, dialog_open_folder, create_file_path, ed25519_verify_message
from srt2audio.ui_gtts import UiGtts
from srt2audio.ui_main import UiMain
from srt2audio.ui_xtts import UiXtts

PUBLIC_KEY = """-----BEGIN PUBLIC KEY-----
MCowBQYDK2VwAyEAipjPLzdP23bFdopjuM4X5zuFjwSc++4TFAIWawBXNCA=
-----END PUBLIC KEY-----"""

GUID = "F93B6C81-CBFB-4F6F-9319-DEA055BE9C41"

SR = 24000


class AudioShot:
    def __init__(self, samples: npt.NDArray, start: float = -1, end: float = -1):
        self.samples = samples
        self.start = start
        self.end = end
        self.real_duration = samples.shape[0] / SR
        if self.start > 0 and self.real_duration > self.end - self.start:
            rate = self.real_duration / (self.end - self.start)
            self.samples = librosa.effects.time_stretch(self.samples, rate=rate)


class QABCMeta(type(QObject), ABCMeta):
    pass


class AbstractSrt2Audio(QObject, ABC, metaclass=QABCMeta):
    progressChanged = pyqtSignal(int)

    def __init__(self, parent: QObject = None):
        super().__init__(parent)
        self._log_callback: Callable = logger.debug
        self._progress: int = 0
        self.is_cancel: bool = False
        self.avail_langs: List[str] = []
        self.lang: str | None = None
        self.avail_voices: List[str] = []
        self.voice: str | None = None

    @property
    def progress(self):
        return self._progress

    @progress.setter
    def progress(self, val: int):
        if val != self._progress:
            self._progress = val
            self.progressChanged.emit(self._progress)

    def is_ready(self) -> bool:
        if self.lang in self.avail_langs and self.voice in self.avail_voices:
            return True
        else:
            return False

    @abstractmethod
    def _do_tts(self, in_text: str) -> Optional[npt.NDArray]:
        pass

    def process_txt_to_audio(self, txt_file: Path, wave_file: Path) -> bool:
        ret = True
        self.is_cancel = False
        with open(txt_file, "r", encoding="utf-8") as f:
            data = f.read().strip()
        if len(data) != 0:
            total_len = len(data)
            progress_len = 0
            tokens = data.split(".")
            shots: List[AudioShot] = []
            nb_samples = 0
            for token in tokens:
                if self.is_cancel:
                    ret = False
                    break
                token = token.strip()
                if len(token) == 0:
                    continue
                samples = self._do_tts(token)
                if samples is None:
                    ret = False
                    break
                shots.append(AudioShot(samples))
                nb_samples += samples.shape[0]
                progress_len += len(token)
                self.progress = round(progress_len * 100 / total_len)

            if ret:
                samples = np.zeros(shape=(nb_samples,), dtype=float)
                indices = 0
                for shot in shots:
                    samples[indices:indices + shot.samples.shape[0]] += shot.samples
                    indices += shot.samples.shape[0]
                sf.write(wave_file, np.column_stack((samples, samples)), samplerate=SR, format='WAV', endian='LITTLE')
        return ret

    def process_srt_to_audio(self, srt_file: Path, wave_file: Path) -> bool:
        ret = True
        self.is_cancel = False
        with open(srt_file, "r", encoding="utf-8") as f:
            generator = srt.parse(f.read())
            subs: List[Subtitle] = list(generator)
        if len(subs) != 0:
            total_duration = subs[-1].end.total_seconds()
            shots: List[AudioShot] = []
            max_end = 0
            for sub in subs:
                if self.is_cancel:
                    ret = False
                    break
                self.progress = round(sub.start.total_seconds() * 100 / total_duration)
                samples = self._do_tts(sub.content)
                if samples is None:
                    ret = False
                    break
                start = sub.start.total_seconds()
                end = sub.end.total_seconds()
                shots.append(AudioShot(samples, start, end))
                if max_end < end:
                    max_end = end
                self.progress = round(sub.end.total_seconds() * 100 / total_duration)

            if ret:
                nb_samples = math.ceil(max_end * SR) + 1  # add 1 for rounding
                samples = np.zeros(shape=(nb_samples,), dtype=float)
                for shot in shots:
                    indices = round(shot.start * SR)
                    samples[indices:indices + shot.samples.shape[0]] += shot.samples
                sf.write(wave_file, np.column_stack((samples, samples)), samplerate=SR, format='WAV', endian='LITTLE')
        return ret


class SrtToAudioGTTS(AbstractSrt2Audio):
    def __init__(self, parent: QObject = None):
        super().__init__(parent=parent)
        self.avail_langs = ["vi", "en", 'zh']
        self.avail_voices = ["google"]

    def _do_tts(self, in_text: str) -> Optional[npt.NDArray]:
        samples = None
        audio_data = gTTS(in_text, lang=self.lang)
        audio_data.GOOGLE_TTS_MAX_CHARS = 200
        try:
            mp3_fp = io.BytesIO()
            audio_data.write_to_fp(mp3_fp)
            mp3_fp.seek(0)

            # mp3 to wave
            audio = AudioSegment.from_file(mp3_fp, format="mp3")
            wav_fp = io.BytesIO()
            audio.export(wav_fp, format="wav")
            wav_fp.seek(0)

            samples, _ = librosa.load(wav_fp, sr=SR, dtype=float)
            time.sleep(1)
        except gTTSError as e:
            self._log_callback(f"{e}")

        return samples


class SrtToAudioXTTS(AbstractSrt2Audio):
    def __init__(self, parent: QObject = None):
        super().__init__(parent=parent)
        self.server = ""

    def _do_tts(self, in_text: str) -> Optional[npt.NDArray]:
        samples = None
        body = {
            "text": in_text,
            "voice": self.voice,
            "lang": self.lang,
        }
        try:
            response = requests.get(f"{self.server}/tts/xtts/inference", json=body, stream=True)
            response.raise_for_status()
            wav_bytes = io.BytesIO(response.content)
            samples, _ = librosa.load(wav_bytes, sr=SR, dtype=float)
        except requests.exceptions.RequestException as e:
            logger.debug(f"Error downloading file: {e}")
        return samples

    @staticmethod
    def do_api_lang(server_url: str) -> List[str]:
        ret = []
        try:
            response = requests.get(f"{server_url}/tts/xtts/langs")
            response.raise_for_status()
            data_dict = response.json()
            ret = data_dict["langs"]
        except requests.exceptions.RequestException as e:
            logger.debug(f"An error occurred: {e}")
        except requests.exceptions.JSONDecodeError as e:
            logger.debug(f"Failed to decode JSON from the response {e}")
        return ret

    @staticmethod
    def do_api_voice(server_url: str) -> List[str]:
        ret = []
        try:
            response = requests.get(f"{server_url}/tts/xtts/voices")
            response.raise_for_status()
            data_dict = response.json()
            ret = data_dict["voices"]
        except requests.exceptions.RequestException as e:
            logger.debug(f"An error occurred: {e}")
        except requests.exceptions.JSONDecodeError as e:
            logger.debug(f"Failed to decode JSON from the response {e}")
        return ret


class TreeItemType(IntEnum):
    FOLDER = QTreeWidgetItem.ItemType.UserType + 1
    SRT_FILE = QTreeWidgetItem.ItemType.UserType + 2
    TXT_FILE = QTreeWidgetItem.ItemType.UserType + 3


class MainWindow(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.__gtts = SrtToAudioGTTS(self)
        self.__gtts._log_callback = self.__add_log
        self.__xtts = SrtToAudioXTTS(self)
        self.__xtts._log_callback = self.__add_log

        self.ui_main = UiMain(self)
        self.ui_gtts = UiGtts(self)
        self.ui_xtts = UiXtts(self)
        self.setCentralWidget(self.ui_main)
        self.setMinimumSize(self.ui_main.size())
        self.setMaximumSize(self.ui_main.size())

        self.ui_main.cbb_tts.addItem("gtts", self.__gtts)
        self.ui_main.cbb_tts.addItem("xtts", self.__xtts)
        self.ui_main.stk_tts.addWidget(self.ui_gtts)
        self.ui_main.stk_tts.addWidget(self.ui_xtts)

        self.bg_thread: WorkerThread | None = None
        self.msgBox: QMessageBox = QMessageBox(
            QMessageBox.Icon.Critical,
            "Error",
            "Error message",
            QMessageBox.StandardButton.Ok
        )
        self.progress_dialog: ProgressDialog = ProgressDialog(self)
        self.bg_thread: WorkerThread = WorkerThread(self.__bg_process)

        self.__connect_signal_slot()

        # start with default gtts
        self.ui_main.cbb_tts.setCurrentIndex(0)
        self.__set_item_cbb_lang()
        self.__set_item_cbb_voice()

    def __set_item_cbb_lang(self):
        tts_backend: AbstractSrt2Audio = self.ui_main.cbb_tts.currentData()
        cbb: QComboBox = self.ui_main.stk_tts.currentWidget().cbb_lang
        cbb.clear()
        for lang in tts_backend.avail_langs:
            cbb.addItem(pycountry.languages.get(alpha_2=lang).name, lang)

    def __set_item_cbb_voice(self):
        tts_backend: AbstractSrt2Audio = self.ui_main.cbb_tts.currentData()
        cbb: QComboBox = self.ui_main.stk_tts.currentWidget().cbb_voice
        cbb.clear()
        for voice in tts_backend.avail_voices:
            cbb.addItem(voice, voice)

    def __connect_signal_slot(self):
        self.__gtts.progressChanged.connect(self.progress_dialog.set_progress)
        self.__xtts.progressChanged.connect(self.progress_dialog.set_progress)

        self.progress_dialog.cancel_btn.clicked.connect(self.__on_progress_dialog_cancel_btn_clicked)
        self.bg_thread.started.connect(self.__on_bg_thread_started)
        self.bg_thread.finished.connect(self.__on_bg_thread_finished)

        self.ui_main.btn_setup.clicked.connect(self.__on_btn_setup_clicked)
        self.ui_main.btn_add_file.clicked.connect(self.__on_btn_add_file_clicked)
        self.ui_main.btn_add_folder.clicked.connect(self.__on_btn_add_folder_clicked)
        self.ui_main.btn_output.clicked.connect(self.__on_btn_output_clicked)
        self.ui_main.btn_clear_log.clicked.connect(self.__on_btn_clear_log_clicked)
        self.ui_main.btn_process.clicked.connect(self.__on_btn_process_clicked)
        self.ui_main.treeview_input.itemClicked.connect(self.__on_tree_item_clicked)

        self.ui_xtts.txt_url.editingFinished.connect(self.__on_ui_xtts_txt_url_edit_finished)

    def __on_ui_xtts_txt_url_edit_finished(self):
        server = self.ui_xtts.txt_url.text().strip()
        langs = SrtToAudioXTTS.do_api_lang(server)
        if len(langs) == 0:
            self.msgBox.setText(f"Could not found language support for xtts in server `{server}`")
            self.msgBox.exec()
            return
        voices = SrtToAudioXTTS.do_api_voice(server)
        if len(voices) == 0:
            self.msgBox.setText(f"Could not found voices support for xtts in server `{server}`")
            self.msgBox.exec()
            return
        self.__xtts.server = server
        self.__xtts.avail_langs = langs
        self.__xtts.avail_voices = voices
        self.__set_item_cbb_lang()
        self.__set_item_cbb_voice()

    def __on_progress_dialog_cancel_btn_clicked(self):
        tts_backend: AbstractSrt2Audio = self.ui_main.cbb_tts.currentData()
        tts_backend.is_cancel = True

    def __on_btn_setup_clicked(self):
        ui = self.ui_main.stk_tts.currentWidget()
        if ui.cbb_lang.currentIndex() == -1:
            self.msgBox.setText("Please select language")
            self.msgBox.exec()
            return
        if ui.cbb_voice.currentIndex() == -1:
            self.msgBox.setText("Please select voice")
            self.msgBox.exec()
            return
        tts_backend: AbstractSrt2Audio = self.ui_main.cbb_tts.currentData()
        tts_backend.lang = ui.cbb_lang.currentData()
        tts_backend.voice = ui.cbb_voice.currentData()
        self.__add_log(f"Setup {self.ui_main.cbb_tts.currentText()}: {tts_backend.lang} -- {tts_backend.voice}")

    def __on_bg_thread_started(self):
        self.progress_dialog.show()

    def __on_bg_thread_finished(self):
        self.progress_dialog.hide()

    def __add_log(self, msg: str):
        logger.debug(msg)
        text = f"{datetime.now().strftime('%d-%b-%Y %H:%M:%S')} - {msg}"
        self.ui_main.txt_log.append(text)
        QApplication.processEvents()

    def __on_btn_add_file_clicked(self):
        files = dialog_open_file(fil="Subtitle Files (*.srt *.txt)", multi_sel=True)
        for file in files:
            file_path = Path(file).resolve()
            parent_path = file_path.parent
            parent_item: QTreeWidgetItem | None = None
            for idx in range(self.ui_main.treeview_input.topLevelItemCount()):
                item = self.ui_main.treeview_input.topLevelItem(idx)
                if parent_path.__str__() == item.text(0):
                    parent_item = item
                    break
            item_type = TreeItemType.SRT_FILE if file_path.suffix.lower() == ".srt" else TreeItemType.TXT_FILE
            if parent_item is None:
                parent_item = create_tree_widget_item(self.ui_main.treeview_input, parent_path.__str__(), TreeItemType.FOLDER)
                create_tree_widget_item(parent_item, file_path.name, item_type)
            else:
                is_dup = False
                for idx in range(parent_item.childCount()):
                    child = parent_item.child(idx)
                    if child.text(0) == file_path.name:
                        is_dup = True
                        break
                if not is_dup:
                    create_tree_widget_item(parent_item, file_path.name, item_type)
            self.ui_main.treeview_input.expandItem(parent_item)

    def __on_btn_add_folder_clicked(self):
        folders = dialog_open_folder()
        for folder in folders:
            folder_path = Path(folder).resolve()
            files = list(folder_path.glob(pattern="*.srt", case_sensitive=False)) + list(folder_path.glob(pattern="*.txt", case_sensitive=False))
            if 0 == len(files):
                continue
            parent_item: QTreeWidgetItem | None = None
            for idx in range(self.ui_main.treeview_input.topLevelItemCount()):
                item = self.ui_main.treeview_input.topLevelItem(idx)
                if item.text(0) == folder:
                    parent_item = item
                    break
            if parent_item is None:
                parent_item = create_tree_widget_item(self.ui_main.treeview_input, str(folder), TreeItemType.FOLDER)
            added_files = [parent_item.child(idx).text(0) for idx in range(parent_item.childCount())]
            for file in files:
                if file.__str__() in added_files:
                    continue
                item_type = TreeItemType.SRT_FILE if file.suffix.lower() == ".srt" else TreeItemType.TXT_FILE
                create_tree_widget_item(parent_item, file.__str__(), item_type)
            self.ui_main.treeview_input.expandItem(parent_item)

    def __on_btn_output_clicked(self):
        folders = dialog_open_folder()
        if len(folders) != 0:
            folder = folders[0]
            self.ui_main.txt_output.setText(folder)

    def __on_btn_clear_log_clicked(self):
        self.ui_main.txt_log.clear()
        QApplication.processEvents()

    def __on_btn_process_clicked(self):
        if 0 == self.ui_main.treeview_input.topLevelItemCount():
            self.msgBox.setText("No SRT files to process")
            self.msgBox.exec()
            return
        if 0 == len(self.ui_main.txt_output.toPlainText()):
            self.msgBox.setText("Please select folder out output audio")
            self.msgBox.exec()
            return
        tts_backend: AbstractSrt2Audio = self.ui_main.cbb_tts.currentData()
        if not tts_backend.is_ready():
            self.msgBox.setText("Please setup TTS first")
            self.msgBox.exec()
            return
        self.bg_thread.start()

    def __bg_process(self):
        tts_backend: AbstractSrt2Audio = self.ui_main.cbb_tts.currentData()
        srt_files: List[Path] = []
        txt_files: List[Path] = []
        it = QTreeWidgetItemIterator(self.ui_main.treeview_input)
        while it.value():
            item = it.value()
            if item.type() == TreeItemType.SRT_FILE:
                srt_files.append(Path(item.parent().text(0)).joinpath(item.text(0)))
            elif item.type() == TreeItemType.TXT_FILE:
                txt_files.append(Path(item.parent().text(0)).joinpath(item.text(0)))
            it += 1

        out_path = Path(self.ui_main.txt_output.toPlainText())
        total_files = len(srt_files) + len(txt_files)
        idx = 1
        for srt_file in srt_files:
            audio_file = create_file_path(out_path, f"{srt_file.stem}{tts_backend.suffix}")
            self.__add_log(f"Process: {srt_file} --> {audio_file}")
            self.progress_dialog.set_content(f"[{idx}/{total_files}]\n{srt_file}")
            tts_backend.process_srt_to_audio(srt_file, audio_file)
        for txt_file in txt_files:
            audio_file = create_file_path(out_path, f"{txt_file.stem}{tts_backend.suffix}")
            self.__add_log(f"Process: {txt_file} --> {audio_file}")
            self.progress_dialog.set_content(f"[{idx}/{total_files}]\n{txt_file}")
            tts_backend.process_txt_to_audio(txt_file, audio_file)

    def __on_tree_item_clicked(self, item: QTreeWidgetItem, column: int):
        if column == 1:
            parent_item = item.parent()
            if parent_item is None:
                idx = self.ui_main.treeview_input.indexOfTopLevelItem(item)
                self.ui_main.treeview_input.takeTopLevelItem(idx)
            else:
                parent_item.removeChild(item)


class LicenseInputDialog(QInputDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(800, 200)
        self.setWindowTitle("Srt2Audio")
        self.setLabelText("User ID")
        self.setOkButtonText("OK")
        self.setCancelButtonText("Cancel")


def main() -> int:
    app = QApplication(sys.argv)

    setting = QSettings("config.ini", QSettings.Format.IniFormat)

    if setting.value("application/app_name") is None:
        setting.setValue("application/app_name", "srt2audio")
    app_name = setting.value("application/app_name")

    if setting.value("application/guid") is None:
        setting.setValue("application/guid", GUID)
    guid = setting.value("application/guid")

    if setting.value("application/user_id") is None:
        setting.setValue("application/user_id", uuid.getnode())
    user_id = setting.value("application/user_id")

    fingerprint = uuid.getnode()
    license_key = f"{app_name}|{fingerprint}"

    license_dialog = LicenseInputDialog()
    license_dialog.layout().setSizeConstraint(QLayout.SizeConstraint.SetDefaultConstraint)
    while not ed25519_verify_message(PUBLIC_KEY, license_key, user_id):
        mb = QMessageBox(QMessageBox.Icon.Critical, license_dialog.windowTitle(), f"User ID is invalid: {user_id}", QMessageBox.StandardButton.Ok)
        mb.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        mb.exec()
        if license_dialog.exec() == QInputDialog.DialogCode.Accepted:
            user_id = license_dialog.textValue()
            setting.setValue("application/user_id", user_id)
        else:
            setting.setValue("application/user_id", uuid.getnode())
            return 1

    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
