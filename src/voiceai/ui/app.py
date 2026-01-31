from __future__ import annotations

import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Optional

from PySide6 import QtCore, QtGui, QtWidgets
import yaml

from ..assistant import (
    create_runtime,
    process_instruction,
    voice_loop,
)
from .theme import apply_dark_theme


@dataclass
class UIState:
    listening: bool = False
    stop_event: Optional[threading.Event] = None
    thread: Optional[threading.Thread] = None


class SettingsWidget(QtWidgets.QWidget):
    def __init__(self, cfg, parent=None):
        super().__init__(parent)
        self.cfg = cfg
        form = QtWidgets.QFormLayout(self)

        self.backend = QtWidgets.QComboBox(); self.backend.addItems(["ollama", "llama_cpp"])
        self.model = QtWidgets.QLineEdit()
        self.model_path = QtWidgets.QLineEdit()
        self.tts_enabled = QtWidgets.QCheckBox()
        self.tts_engine = QtWidgets.QComboBox(); self.tts_engine.addItems(["auto","say","pyttsx3","piper"])
        self.tts_voice = QtWidgets.QLineEdit()
        self.tts_rate = QtWidgets.QSpinBox(); self.tts_rate.setRange(80, 300)
        self.hotword = QtWidgets.QLineEdit()
        self.confirm_non_dictation = QtWidgets.QCheckBox()
        self.allow_run_command = QtWidgets.QCheckBox()
        self.max_command_chars = QtWidgets.QSpinBox(); self.max_command_chars.setRange(50, 2000)
        self.command_allowlist = QtWidgets.QPlainTextEdit()
        self.beep_on_hotword = QtWidgets.QCheckBox()
        self.beep_freq = QtWidgets.QSpinBox(); self.beep_freq.setRange(100, 5000)
        self.beep_ms = QtWidgets.QSpinBox(); self.beep_ms.setRange(20, 1000)
        self.beep_volume = QtWidgets.QDoubleSpinBox(); self.beep_volume.setRange(0.0, 1.0); self.beep_volume.setSingleStep(0.05)

        form.addRow("Backend", self.backend)
        form.addRow("Model", self.model)
        form.addRow("Model Path", self.model_path)
        form.addRow("TTS Enabled", self.tts_enabled)
        form.addRow("TTS Engine", self.tts_engine)
        form.addRow("TTS Voice", self.tts_voice)
        form.addRow("TTS Rate", self.tts_rate)
        form.addRow("Hotword", self.hotword)
        form.addRow("Confirm non-dictation", self.confirm_non_dictation)
        form.addRow("Allow run_command", self.allow_run_command)
        form.addRow("Max command chars", self.max_command_chars)
        form.addRow("Command allowlist (one per line)", self.command_allowlist)
        form.addRow("Beep on hotword", self.beep_on_hotword)
        form.addRow("Beep freq", self.beep_freq)
        form.addRow("Beep ms", self.beep_ms)
        form.addRow("Beep volume", self.beep_volume)

        self.load_from_cfg()

    def load_from_cfg(self):
        c = self.cfg
        self.backend.setCurrentText(c.backend)
        self.model.setText(c.model)
        self.model_path.setText(c.model_path)
        self.tts_enabled.setChecked(c.tts_enabled)
        self.tts_engine.setCurrentText(c.tts_engine)
        self.tts_voice.setText(c.tts_voice or "")
        self.tts_rate.setValue(c.tts_rate)
        self.hotword.setText(c.hotword)
        self.confirm_non_dictation.setChecked(c.confirm_non_dictation)
        self.allow_run_command.setChecked(c.allow_run_command)
        self.max_command_chars.setValue(c.max_command_chars)
        self.command_allowlist.setPlainText("\n".join(getattr(c, "command_allowlist", []) or []))
        self.beep_on_hotword.setChecked(getattr(c, "beep_on_hotword", True))
        self.beep_freq.setValue(getattr(c, "beep_freq", 880))
        self.beep_ms.setValue(getattr(c, "beep_ms", 120))
        self.beep_volume.setValue(float(getattr(c, "beep_volume", 0.25)))

    def collect(self) -> dict:
        return {
            "backend": self.backend.currentText(),
            "model": self.model.text().strip(),
            "model_path": self.model_path.text().strip(),
            "tts_enabled": self.tts_enabled.isChecked(),
            "tts_engine": self.tts_engine.currentText(),
            "tts_voice": self.tts_voice.text().strip() or None,
            "tts_rate": int(self.tts_rate.value()),
            "hotword": self.hotword.text().strip(),
            "confirm_non_dictation": self.confirm_non_dictation.isChecked(),
            "allow_run_command": self.allow_run_command.isChecked(),
            "max_command_chars": int(self.max_command_chars.value()),
            "command_allowlist": [ln.strip() for ln in self.command_allowlist.toPlainText().splitlines() if ln.strip()],
            "beep_on_hotword": self.beep_on_hotword.isChecked(),
            "beep_freq": int(self.beep_freq.value()),
            "beep_ms": int(self.beep_ms.value()),
            "beep_volume": float(self.beep_volume.value()),
        }


class ChatWindow(QtWidgets.QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("VoiceAI Assistant")
        self.resize(760, 560)

        central = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(central)

        self.tabs = QtWidgets.QTabWidget()

        # Chat tab
        chat_tab = QtWidgets.QWidget(); chat_layout = QtWidgets.QVBoxLayout(chat_tab)
        self.chat = QtWidgets.QPlainTextEdit(readOnly=True)
        self.input = QtWidgets.QLineEdit()
        self.input.setPlaceholderText("Text eingeben und Enter drücken…")
        self.send_btn = QtWidgets.QPushButton("Senden")
        self.listen_btn = QtWidgets.QPushButton("Zuhören starten")
        self.status_lbl = QtWidgets.QLabel("Bereit"); self.status_lbl.setObjectName("title")

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.addWidget(self.listen_btn)
        btn_row.addStretch()
        btn_row.addWidget(self.send_btn)

        chat_layout.addWidget(self.chat)
        chat_layout.addWidget(self.input)
        chat_layout.addLayout(btn_row)
        chat_layout.addWidget(self.status_lbl)

        self.tabs.addTab(chat_tab, "Chat")
        self.settings_holder = QtWidgets.QWidget()
        self.tabs.addTab(self.settings_holder, "Settings")

        layout.addWidget(self.tabs)

        self.setCentralWidget(central)

    def append(self, text: str) -> None:
        self.chat.appendPlainText(text)


class TrayApp(QtWidgets.QApplication):
    def __init__(self, argv):
        super().__init__(argv)
        self.setApplicationName("VoiceAI")
        apply_dark_theme(self)

        # Runtime
        self.cfg, self.stt, self.backend, self.tts_opts = create_runtime("configs/default.yml")

        # UI
        self.window = ChatWindow()
        self.settings = SettingsWidget(self.cfg)
        # replace placeholder tab with real settings
        idx = self.window.tabs.indexOf(self.window.settings_holder)
        if idx != -1:
            self.window.tabs.removeTab(idx)
        self.window.tabs.addTab(self.settings, "Settings")
        self.save_apply_btn = QtWidgets.QPushButton("Save & Apply")
        if isinstance(self.settings.layout(), QtWidgets.QFormLayout):
            self.settings.layout().addRow(self.save_apply_btn)
        else:
            self.settings.layout().addWidget(self.save_apply_btn)
        self.save_apply_btn.clicked.connect(self.save_and_apply)
        self.state = UIState()
        self.bus = UiBus()
        self.bus.log.connect(self.window.append)
        self.bus.status.connect(self._on_status_main)
        self.bus.type_text.connect(self._do_type_text)
        self.bus.press_keys.connect(self._do_press_keys)

        # Tray icon
        icon = self._make_icon()
        self.tray = QtWidgets.QSystemTrayIcon(icon)
        self.menu = QtWidgets.QMenu()
        self.action_show = self.menu.addAction("Assistant öffnen")
        self.action_toggle = self.menu.addAction("Zuhören starten")
        self.menu.addSeparator()
        self.action_quit = self.menu.addAction("Beenden")
        self.tray.setContextMenu(self.menu)
        self.tray.setToolTip("VoiceAI Assistant")
        self.tray.show()

        # Signals
        self.action_show.triggered.connect(self.toggle_window)
        self.action_toggle.triggered.connect(self.toggle_listen)
        self.action_quit.triggered.connect(self.quit)
        self.tray.activated.connect(self._tray_activated)
        self.window.send_btn.clicked.connect(self.send_text)
        self.window.input.returnPressed.connect(self.send_text)
        self.window.listen_btn.clicked.connect(self.toggle_listen)

        self.log("Assistant gestartet. Klicke das Tray-Icon, um das Fenster zu öffnen.")

        # Auto-start listening in background
        self.toggle_listen(start=True)

    def _make_icon(self) -> QtGui.QIcon:
        # Create a simple blue circle icon
        pix = QtGui.QPixmap(64, 64)
        pix.fill(QtGui.QColor("transparent"))
        p = QtGui.QPainter(pix)
        p.setRenderHint(QtGui.QPainter.Antialiasing)
        p.setBrush(QtGui.QBrush(QtGui.QColor(30, 144, 255)))
        p.setPen(QtGui.QPen(QtGui.QColor(20, 20, 20)))
        p.drawEllipse(4, 4, 56, 56)
        p.end()
        return QtGui.QIcon(pix)

    def _tray_activated(self, reason: QtWidgets.QSystemTrayIcon.ActivationReason):
        if reason == QtWidgets.QSystemTrayIcon.Trigger:
            self.toggle_window()

    def toggle_window(self):
        if self.window.isVisible():
            self.window.hide()
        else:
            self.window.show()
            self.window.raise_()
            self.window.activateWindow()

    def _callbacks(self) -> Dict[str, Callable[[str], None]]:
        return {
            "heard": lambda s: self.bus.log.emit(f"Du: {s}"),
            "llm": lambda s: self.bus.log.emit(f"LLM: {s}"),
            "exec": lambda s: self.bus.log.emit(f"Ausgeführt: {s}"),
            "status": lambda s: self.bus.status.emit(s),
            "type": lambda txt: self.bus.type_text.emit(txt),
            "keys": lambda ks: self.bus.press_keys.emit(list(ks)),
            "cmd_out": lambda s: self.bus.log.emit("stdout:\n" + s),
            "cmd_err": lambda s: self.bus.log.emit("stderr:\n" + s),
        }

    def _on_status_main(self, s: str) -> None:
        # Runs on main thread thanks to Qt signal/slot
        if s == "hotword":
            self.window.status_lbl.setText("Hotword erkannt — höre Befehl…")
        elif s == "ready":
            self.window.status_lbl.setText("Bereit")
        elif s.startswith("confirm_prompt:"):
            self.window.status_lbl.setText("Bestätigung erforderlich…")
        elif s.startswith("confirm_reply:"):
            self.window.status_lbl.setText("Bestätigung erkannt")
        else:
            self.window.status_lbl.setText(s)

    def toggle_listen(self, start: Optional[bool] = None):
        if start is None:
            start = not self.state.listening
        if start and not self.state.listening:
            self.state.stop_event = threading.Event()
            self.state.thread = threading.Thread(
                target=voice_loop,
                args=(self.cfg, self.stt, self.backend, self.tts_opts, self._callbacks(), self.state.stop_event),
                daemon=True,
            )
            self.state.thread.start()
            self.state.listening = True
            self.window.listen_btn.setText("Zuhören stoppen")
            self.action_toggle.setText("Zuhören stoppen")
            self.log("Zuhören gestartet.")
        elif not start and self.state.listening:
            if self.state.stop_event:
                self.state.stop_event.set()
            self.state.listening = False
            self.window.listen_btn.setText("Zuhören starten")
            self.action_toggle.setText("Zuhören starten")
            self.log("Zuhören gestoppt.")

    def send_text(self):
        text = self.window.input.text().strip()
        if not text:
            return
        self.window.input.clear()
        self.log(f"Du: {text}")
        threading.Thread(
            target=self._process_text_bg, args=(text,), daemon=True
        ).start()

    def _process_text_bg(self, text: str):
        try:
            res = process_instruction(
                text, self.cfg, self.stt, self.backend, self.tts_opts, self._callbacks()
            )
            self.log(f"Ergebnis: {res}")
        except Exception as e:
            self.log(f"Fehler: {e}")

    def log(self, msg: str):
        # Safe logging via signal into main thread
        self.bus.log.emit(msg)

    @QtCore.Slot(str)
    def _do_type_text(self, text: str):
        # Execute typing on main thread to avoid CGEvent crashes on macOS
        try:
            from ..tools.typing import type_text as do_type

            do_type(text)
        except Exception as e:
            self.bus.log.emit(f"Type-Error: {e}")

    @QtCore.Slot(list)
    def _do_press_keys(self, keys: list):
        try:
            from ..tools.typing import press_keys as do_keys

            do_keys(keys)
        except Exception as e:
            self.bus.log.emit(f"Keys-Error: {e}")

    def save_and_apply(self):
        # Persist settings to configs/default.yml
        cfg_path = Path("configs/default.yml")
        data = yaml.safe_load(cfg_path.read_text())
        data.update(self.settings.collect())
        cfg_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True))
        # Recreate runtime with new config
        was_listening = self.state.listening
        if was_listening:
            self.toggle_listen(start=False)
        self.cfg, self.stt, self.backend, self.tts_opts = create_runtime("configs/default.yml")
        self.settings.cfg = self.cfg
        self.settings.load_from_cfg()
        if was_listening:
            self.toggle_listen(start=True)
        self.bus.log.emit("Einstellungen übernommen.")


class UiBus(QtCore.QObject):
    log = QtCore.Signal(str)
    status = QtCore.Signal(str)
    type_text = QtCore.Signal(str)
    press_keys = QtCore.Signal(list)


def run():
    app = TrayApp([])
    return app.exec()
