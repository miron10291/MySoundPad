import sys, os, json, threading
import numpy as np
import sounddevice as sd
import soundfile as sf
from PySide6.QtCore import Qt, QObject, QTimer, QSize
from PySide6.QtGui import QIcon, QFont, QAction
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QGridLayout, QPushButton,
    QFileDialog, QVBoxLayout, QHBoxLayout, QLabel, QComboBox,
    QSlider, QMessageBox, QScrollArea, QInputDialog, QMenu, QFrame,
    QDialog, QTabWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QAbstractItemView, QSystemTrayIcon,
    QCheckBox
)
from pynput import keyboard

CONFIG_FILE = "soundpad_config.json"
APP_NAME = "My SoundPad"
AUTOSTART_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

def get_app_dir():
    """Папка для профиля и звуков — Documents\\MySoundPad."""
    docs = os.path.join(os.path.expanduser("~"), "Documents")
    app_dir = os.path.join(docs, "MySoundPad")
    os.makedirs(app_dir, exist_ok=True)
    os.makedirs(os.path.join(app_dir, "Sounds"), exist_ok=True)
    return app_dir

def config_path():
    return os.path.join(get_app_dir(), CONFIG_FILE)

def set_autostart(enable):
    """Включает/выключает автозапуск через реестр Windows."""
    if sys.platform != "win32":
        return
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTOSTART_KEY, 0, winreg.KEY_SET_VALUE)
        if enable:
            exe = sys.executable
            if getattr(sys, "frozen", False):  # собранный exe
                cmd = f'"{exe}"'
            else:
                cmd = f'"{exe}" "{os.path.abspath(__file__)}"'
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
    except Exception:
        pass

def is_autostart_enabled():
    if sys.platform != "win32":
        return False
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, AUTOSTART_KEY, 0, winreg.KEY_READ)
        val, _ = winreg.QueryValueEx(key, APP_NAME)
        winreg.CloseKey(key)
        return bool(val)
    except Exception:
        return False

THEMES = {
    "midnight": {
        "name": "Полночь (сине-зелёный)",
        "bg1": "#0e1a1e", "bg2": "#0b3b36",
        "panel": "rgba(255,255,255,0.05)", "panel_border": "rgba(255,255,255,0.10)",
        "text": "#e6f2f0", "text_dim": "#94b5b1",
        "accent": "#2dd4bf", "accent_hover": "#5eead4", "accent2": "#38bdf8",
        "danger": "#f87171",
        "glass": "rgba(255,255,255,0.09)", "glass_border": "rgba(255,255,255,0.42)",
        "glass_text": "#ffffff", "tile_border": "rgba(255,255,255,0.40)",
    },
    "ocean": {
        "name": "Океан (синий)",
        "bg1": "#0a1226", "bg2": "#0e7490",
        "panel": "rgba(255,255,255,0.05)", "panel_border": "rgba(255,255,255,0.10)",
        "text": "#e3eef7", "text_dim": "#8fb0c8",
        "accent": "#38bdf8", "accent_hover": "#7dd3fc", "accent2": "#818cf8",
        "danger": "#f87171",
        "glass": "rgba(255,255,255,0.09)", "glass_border": "rgba(255,255,255,0.42)",
        "glass_text": "#ffffff", "tile_border": "rgba(255,255,255,0.40)",
    },
    "light": {
        "name": "Светлая",
        "bg1": "#eef6fb", "bg2": "#cfe8ef",
        "panel": "rgba(255,255,255,0.55)", "panel_border": "rgba(30,64,90,0.12)",
        "text": "#0f2030", "text_dim": "#5d7488",
        "accent": "#0ea5e9", "accent_hover": "#38bdf8", "accent2": "#6366f1",
        "danger": "#dc2626",
        "glass": "rgba(255,255,255,0.6)", "glass_border": "rgba(30,64,90,0.15)",
        "glass_text": "#0f2030", "tile_border": "rgba(30,64,90,0.35)",
    },
}

def build_app_qss(t):
    return f"""
QMainWindow, QWidget#Central {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:1, stop:0 {t['bg1']}, stop:1 {t['bg2']});
}}
QLabel {{ color: {t['text']}; font-size: 13px; font-weight: 500; }}
QLabel#Sub {{ color: {t['text_dim']}; font-size: 12px; font-weight: 400; }}
QPushButton#Tool {{
    background: {t['panel']}; color: {t['text']};
    border: 1px solid {t['panel_border']}; border-radius: 10px;
    padding: 8px 16px; font-size: 13px; font-weight: 600;
}}
QPushButton#Tool:hover {{ border-color: {t['accent']}; color: {t['accent_hover']}; }}
QPushButton#Stop {{
    background: {t['danger']}; color: white; border: none; border-radius: 10px;
    padding: 8px 18px; font-weight: 700;
}}
QPushButton#Stop:hover {{ background: #fca5a5; }}
QPushButton#Pause {{
    background: {t['panel']}; color: {t['text']}; border: 1px solid {t['panel_border']};
    border-radius: 10px; padding: 8px 18px; font-weight: 700;
}}
QPushButton#Pause:hover {{ border-color: {t['accent']}; }}
QPushButton#PauseActive {{
    background: {t['accent']}; color: #06120f; border: none;
    border-radius: 10px; padding: 8px 18px; font-weight: 700;
}}
QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {t['panel_border']}; border-radius: 5px; min-height: 24px; }}
QScrollBar::handle:vertical:hover {{ background: {t['accent']}; }}
QComboBox {{
    background: {t['panel']}; color: {t['text']}; border: 1px solid {t['panel_border']};
    border-radius: 10px; padding: 6px 12px; min-height: 24px;
}}
QComboBox QAbstractItemView {{
    background: {t['accent2']}; color: #ffffff;
    selection-background-color: {t['accent']}; selection-color: #06120f;
}}
QSlider::groove:horizontal {{ height: 6px; background: {t['panel_border']}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{
    background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 {t['accent']}, stop:1 {t['accent2']});
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: #ffffff; width: 16px; height: 16px;
    margin: -6px 0; border-radius: 8px;
}}
QPushButton#AddTile {{
    background: {t['glass']}; color: {t['accent_hover']};
    border: 1px dashed {t['accent']}; border-radius: 18px;
    font-size: 30px; font-weight: 300;
}}
QPushButton#AddTile:hover {{ background: {t['accent']}; color: #06120f; border-style: solid; }}
QToolTip {{
    background: {t['accent2']}; color: #ffffff; border: 1px solid {t['panel_border']}; padding: 6px;
}}
"""

def build_glass_qss(t):
    return f"""
QWidget#Glass {{
    background: {t['glass']};
    border: 2px dashed {t['tile_border']};
    border-radius: 18px;
}}
QWidget#Glass:hover {{
    background: {t['glass']};
    border: 2px solid {t['accent']};
}}
QWidget#Glass:pressed {{ background: {t['accent2']}; border-color: {t['accent2']}; }}
QLabel#GT {{
    color: {t['glass_text']}; font-size: 15px; font-weight: 800;
    background: transparent;
}}
QLabel#GH {{
    color: {t['text_dim']}; font-size: 11px; font-weight: 700;
    background: transparent;
}}
QWidget#Glass:hover QLabel#GH {{ color: {t['accent_hover']}; }}
"""

SETT_QSS = """
QDialog { background: #f2f5f8; }
QLabel { color: #15232e; font-size: 13px; font-weight: 600; }
QLabel#Hint { color: #667885; font-size: 12px; font-weight: 400; }
QTabWidget::pane { border: 1px solid #d7dee4; background: #ffffff; border-radius: 8px; top: -1px; }
QTabBar::tab {
    background: #e6ecf1; color: #33414d; padding: 8px 18px;
    border: 1px solid #d7dee4; border-bottom: none; border-top-left-radius: 8px; border-top-right-radius: 8px;
    margin-right: 2px; font-weight: 600;
}
QTabBar::tab:selected { background: #ffffff; color: #0ea5e9; }
QTableWidget {
    background: #ffffff; color: #15232e; border: 1px solid #d7dee4;
    gridline-color: #e6ebef; border-radius: 6px;
}
QTableWidget::item:hover { background: #d9edf8; }
QTableWidget::item:selected { background: #b8e3f5; color: #06283d; }
QTableWidget::item { padding: 6px; }
QHeaderView::section {
    background: #eef2f6; color: #33414d; padding: 6px; border: 1px solid #d7dee4; font-weight: 700;
}
QLineEdit { background: #ffffff; border: 1px solid #ccd5dc; border-radius: 6px; padding: 6px; }
QGroupBox {
    border: 1px solid #d7dee4; border-radius: 8px; margin-top: 12px; font-weight: 700; color: #33414d;
}
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 4px; }
QPushButton {
    background: #e3e9ee; color: #15232e; border: 1px solid #ccd5dc;
    border-radius: 8px; padding: 7px 14px; font-weight: 600;
}
QPushButton:hover { background: #dbe7f1; border-color: #0ea5e9; color: #0369a1; }
QPushButton#Primary { background: #0ea5e9; color: #ffffff; border: none; }
QPushButton#Primary:hover { background: #38bdf8; color: #ffffff; }
QPushButton#Danger { background: #fdecec; color: #b91c1c; border: 1px solid #f5c2c2; }
QPushButton#Danger:hover { background: #b91c1c; color: #fff; }
QComboBox {
    background: #ffffff; color: #15232e; border: 1px solid #ccd5dc;
    border-radius: 6px; padding: 6px; min-height: 20px;
}
"""

class AudioEngine(QObject):
    def __init__(self):
        super().__init__()
        self.sample_rate = 44100
        self.stream = None
        self.master_volume = 0.8
        self.active = []
        self.lock = threading.Lock()
        self.is_paused = False

    def set_device(self, device_index):
        self.stop()
        try:
            self.stream = sd.OutputStream(
                samplerate=self.sample_rate, blocksize=2048, channels=2,
                device=device_index, callback=self._cb)
            self.stream.start()
        except Exception as e:
            print("Аудио-ошибка:", e)

    def stop(self):
        if self.stream:
            try: self.stream.stop(); self.stream.close()
            except Exception: pass
            self.stream = None

    def _resample(self, data, orig_sr):
        if orig_sr == self.sample_rate: return data
        ratio = self.sample_rate / orig_sr
        new_len = int(len(data) * ratio)
        idx = np.linspace(0, len(data) - 1, new_len)
        return np.interp(idx, np.arange(len(data)), data)

    def play_file(self, path, volume=1.0):
        try:
            data, sr = sf.read(path, dtype="float32", always_2d=True)
        except Exception as e:
            print("Не прочитать:", e); return
        data = self._resample(data, sr)
        if data.shape[1] == 1:
            data = np.repeat(data, 2, axis=1)
        elif data.shape[1] > 2:
            data = data[:, :2]
        with self.lock:
            self.active = [s for s in self.active if s.get("file") != path]
            self.active.append({"file": path, "data": data, "pos": 0, "volume": volume})

    def stop_all(self):
        with self.lock: self.active.clear()
        self.is_paused = False

    def toggle_pause(self):
        self.is_paused = not self.is_paused
        return self.is_paused

    def _cb(self, outdata, frames, time, status):
        outdata[:] = 0
        if self.is_paused: return
        with self.lock:
            done = []
            for s in self.active:
                rem = len(s["data"]) - s["pos"]
                take = min(rem, frames)
                outdata[:take] += s["data"][s["pos"]:s["pos"]+take] * s["volume"]
                s["pos"] += take
                if s["pos"] >= len(s["data"]): done.append(s)
            for d in done: self.active.remove(d)
        np.clip(outdata, -1, 1, out=outdata)
        outdata *= self.master_volume

def get_key_name(key):
    if hasattr(key, "char") and key.char:
        return key.char.lower()
    name = str(key).replace("Key.", "")
    if name.startswith("num_"): return name
    if name.startswith("f") and name[1:].isdigit(): return name
    return name

class KeyGrabberDialog(QDialog):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setStyleSheet(
            "QDialog{background:#16222c;}"
            "QLabel{color:#eaf2f7;font-weight:600;}")
        self.setFixedSize(360, 130)
        self.result_key = None
        layout = QVBoxLayout(self)
        self.lbl = QLabel("Нажмите нужную клавишу...")
        self.lbl.setAlignment(Qt.AlignCenter)
        self.lbl.setStyleSheet("font-size:14px;color:#8397a6;")
        layout.addWidget(self.lbl)
        self.lbl_key = QLabel()
        self.lbl_key.setAlignment(Qt.AlignCenter)
        self.lbl_key.setStyleSheet(
            "font-size:26px;font-weight:800;color:#22c1f5;"
            "border:2px solid #22c1f5;border-radius:10px;padding:8px;")
        self.lbl_key.hide()
        layout.addWidget(self.lbl_key)
        self.lbl_hint = QLabel("Отпустите клавишу — она применится автоматически")
        self.lbl_hint.setAlignment(Qt.AlignCenter)
        self.lbl_hint.setStyleSheet("font-size:11px;color:#667e8d;")
        layout.addWidget(self.lbl_hint)

        self.listener = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self.listener.start()
        self._locked = False

    def _on_press(self, key):
        if self._locked: return
        self.result_key = get_key_name(key)
        self.lbl.setText("Клавиша захвачена:")
        self.lbl_key.setText(self.result_key.upper())
        self.lbl_key.show()
        self.lbl_hint.setText("Отпустите клавишу")
        return False

    def _on_release(self, key):
        if self._locked: return
        self._locked = True
        QTimer.singleShot(250, self.accept)
        return False

    def closeEvent(self, event):
        self.listener.stop()
        super().closeEvent(event)

class GlassTile(QWidget):
    def __init__(self, parent, engine, label, path=None, hotkey=None):
        super().__init__()
        self.parent = parent
        self.engine = engine
        self.path = path
        self.hotkey = hotkey
        self.volume = 1.0
        self.setObjectName("Glass")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setMinimumSize(170, 92)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(4)
        self.lbl_title = QLabel(label)
        self.lbl_title.setObjectName("GT")
        self.lbl_title.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl_title)
        self.lbl_hint = QLabel()
        self.lbl_hint.setObjectName("GH")
        self.lbl_hint.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.lbl_hint)
        if self.hotkey:
            self.lbl_hint.setText(f"⌨ {self.hotkey}")

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.play()
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event):
        self._menu(event.globalPos())

    def play(self):
        if not self.path:
            self.lbl_hint.setText("ПКМ → выбрать звук")
            return
        if not os.path.exists(self.path):
            self.lbl_hint.setText("⚠ файл не найден")
            self._choose_file()
            return
        self.engine.play_file(self.path, volume=self.volume)

    def _menu(self, global_pos):
        m = QMenu(self)
        m.setStyleSheet(
            "QMenu{background:#1c2730;color:#ecf2f6;border:1px solid #2f3d48;border-radius:8px;padding:6px;}"
            "QMenu::item{padding:7px 24px;border-radius:6px;}"
            "QMenu::item:selected{background:#0ea5e9;} "
            "QMenu::separator{height:1px;background:#2f3d48;margin:4px 6px;}")
        a_file = m.addAction("Выбрать звук...")
        a_rename = m.addAction("Переименовать...")
        a_key = m.addAction("Горячая клавиша...")
        a_vol = m.addAction("Громкость...")
        m.addSeparator()
        a_del = m.addAction("Удалить")
        a_del.setProperty("danger", True)
        act = m.exec(global_pos)
        if act == a_file:
            self._choose_file()
        elif act == a_rename:
            self._rename()
        elif act == a_key:
            self._set_key()
        elif act == a_vol:
            self._set_volume()
        elif act == a_del:
            self.parent.remove_tile(self)

    def _choose_file(self):
        f, _ = QFileDialog.getOpenFileName(self, "Звук", "", "Аудио (*.wav *.mp3 *.flac *.ogg *.m4a)")
        if f:
            self.path = f
            self.lbl_title.setText(os.path.basename(f)[:22])
            self.parent.status.setText(f"Звук назначен: {os.path.basename(f)}")

    def _rename(self):
        n, ok = QInputDialog.getText(self, "Имя", "Название:", text=self.lbl_title.text())
        if ok and n:
            self.lbl_title.setText(n)

    def _set_key(self):
        dlg = KeyGrabberDialog(self, f"Клавиша для '{self.lbl_title.text()}'")
        dlg.exec()
        if dlg.result_key:
            self.hotkey = dlg.result_key
            self.lbl_hint.setText(f"⌨ {self.hotkey}")
            self.parent.save_config()

    def _set_volume(self):
        if not self.path:
            self._choose_file()
        perc = int(self.volume * 100)
        val, ok = QInputDialog.getInt(self, "Громкость", "Процент громкости:", perc, 1, 200, 5)
        if ok:
            self.volume = max(0.0, val / 100.0)
            self.lbl_hint.setText(f"{val}%")
            self.parent.save_config()

    def to_dict(self):
        return {"label": self.lbl_title.text(), "path": self.path,
                "hotkey": self.hotkey, "volume": self.volume}

class SettingsDialog(QDialog):
    def __init__(self, parent, engine):
        super().__init__(parent)
        self.parent = parent
        self.engine = engine
        self.setWindowTitle("Настройки")
        self.resize(720, 560)
        self.setStyleSheet(SETT_QSS)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        tabs = QTabWidget()

        app_tab = QWidget()
        al = QVBoxLayout(app_tab)
        al.addWidget(QLabel("Тема оформления"))
        self.theme_combo = QComboBox()
        for key, t in THEMES.items():
            self.theme_combo.addItem(t["name"], key)
        idx = self.theme_combo.findData(self.parent.theme)
        if idx >= 0:
            self.theme_combo.setCurrentIndex(idx)
        self.theme_combo.currentIndexChanged.connect(self._change_theme)
        al.addWidget(self.theme_combo)
        hint = QLabel("Изменяется сразу. Стеклянные плитки адаптируются под тему.")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        al.addWidget(hint)
        al.addStretch()
        tabs.addTab(app_tab, "Внешний вид")

        gen_tab = QWidget()
        gl = QVBoxLayout(gen_tab)
        self.chk_autostart = QCheckBox("Запускать My SoundPad при включении Windows")
        self.chk_autostart.setChecked(is_autostart_enabled())
        gl.addWidget(self.chk_autostart)
        h2 = QLabel("При закрытии программа сворачивается в трей и продолжает работать (горячие клавиши активны). Выход — через меню иконки в трее.")
        h2.setObjectName("Hint")
        h2.setWordWrap(True)
        gl.addWidget(h2)
        gl.addStretch()
        tabs.addTab(gen_tab, "Общее")

        dev_tab = QWidget()
        dl = QVBoxLayout(dev_tab)
        dl.addWidget(QLabel("Устройство воспроизведения"))
        self.out_combo = QComboBox()
        for i, d in enumerate(sd.query_devices()):
            if d["max_output_channels"] > 0:
                self.out_combo.addItem(f"{d['name']}", i)
                if i == self.parent.current_out_idx:
                    self.out_combo.setCurrentIndex(self.out_combo.count() - 1)
        dl.addWidget(self.out_combo)
        self.lbl_out = QLabel(f"Выбрано: {self.out_combo.currentText()}")
        self.lbl_out.setStyleSheet("color:#0ea5e9; font-weight:bold;")
        dl.addWidget(self.lbl_out)
        self.out_combo.currentIndexChanged.connect(
            lambda: self.lbl_out.setText(f"Выбрано: {self.out_combo.currentText()}"))
        h = QLabel("Для передачи звука в Discord выберите виртуальный аудиокабель (VB-Audio Cable).")
        h.setObjectName("Hint")
        h.setWordWrap(True)
        dl.addWidget(h)
        dl.addStretch()
        tabs.addTab(dev_tab, "Устройства")

        hk_tab = QWidget()
        hl = QVBoxLayout(hk_tab)
        hl.addWidget(QLabel("Специальные горячие клавиши"))
        self.hk_table = QTableWidget(0, 2)
        self.hk_table.setHorizontalHeaderLabels(["Действие", "Клавиша"])
        self.hk_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.hk_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.hk_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.hk_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.hk_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.hk_table.setFocusPolicy(Qt.NoFocus)
        self.hk_table.verticalHeader().setVisible(False)
        self.hk_table.setMouseTracking(True)
        self.hk_table.cellClicked.connect(self._clicked_special_hk)
        hl.addWidget(self.hk_table)

        hl.addSpacing(12)
        hl.addWidget(QLabel("Клавиши для плиток со звуками"))
        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Кнопка", "Клавиша"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.verticalHeader().setVisible(False)
        self.table.setMouseTracking(True)
        self.table.cellClicked.connect(self._clicked_tile_hk)
        hl.addWidget(self.table)

        hint = QLabel("Наведите курсор на строку и кликните — появится окно «Нажмите клавишу», затем нажмите её на клавиатуре.")
        hint.setObjectName("Hint")
        hint.setWordWrap(True)
        hl.addWidget(hint)
        hl.addStretch()
        tabs.addTab(hk_tab, "Горячие клавиши")

        layout.addWidget(tabs, 1)

        bottom = QHBoxLayout()
        bottom.addStretch()
        btn_ok = QPushButton("OK")
        btn_ok.setObjectName("Primary")
        btn_ok.clicked.connect(self._save_settings)
        btn_cancel = QPushButton("Отмена")
        btn_cancel.clicked.connect(self.reject)
        bottom.addWidget(btn_cancel)
        bottom.addWidget(btn_ok)
        layout.addLayout(bottom)

        self._update_hk_table()
        self._refresh_table()

    def _change_theme(self, idx):
        key = self.theme_combo.itemData(idx)
        self.parent.theme = key
        self.parent.apply_theme()
        self.parent.save_config(quiet=True)

    def _update_hk_table(self):
        p = self.parent
        items = [
            ("Пауза / Продолжить", p.hotkey_pause),
            ("Стоп", p.hotkey_stop),
            ("Следующий трек", p.hotkey_next),
            ("Предыдущий трек", p.hotkey_prev),
            ("Мьют микрофона", p.hotkey_mute)
        ]
        self.hk_table.setRowCount(len(items))
        for i, (name, key) in enumerate(items):
            self.hk_table.setItem(i, 0, QTableWidgetItem(name))
            self.hk_table.setItem(i, 1, QTableWidgetItem(key or "—"))

    def _refresh_table(self):
        self.table.setRowCount(len(self.parent.buttons))
        for i, b in enumerate(self.parent.buttons):
            self.table.setItem(i, 0, QTableWidgetItem(b.lbl_title.text()))
            self.table.setItem(i, 1, QTableWidgetItem(b.hotkey or "—"))

    def _clicked_special_hk(self, row, col):
        if row < 0 or row >= self.hk_table.rowCount(): return
        row = self.hk_table.currentRow()
        dlg = KeyGrabberDialog(self, "Нажмите клавишу")
        dlg.exec()
        if dlg.result_key:
            if row == 0: self.parent.hotkey_pause = dlg.result_key
            elif row == 1: self.parent.hotkey_stop = dlg.result_key
            elif row == 2: self.parent.hotkey_next = dlg.result_key
            elif row == 3: self.parent.hotkey_prev = dlg.result_key
            elif row == 4: self.parent.hotkey_mute = dlg.result_key
            self._update_hk_table()

    def _clicked_tile_hk(self, row, col):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.parent.buttons): return
        b = self.parent.buttons[row]
        dlg = KeyGrabberDialog(self, f"Клавиша для '{b.lbl_title.text()}'")
        dlg.exec()
        if dlg.result_key:
            b.hotkey = dlg.result_key
            b.lbl_hint.setText(f"⌨ {b.hotkey}")
            self._refresh_table()

    def _save_settings(self):
        idx = self.out_combo.currentData()
        if idx is not None:
            self.parent.current_out_idx = idx
            self.engine.set_device(idx)
        set_autostart(self.chk_autostart.isChecked())
        self.parent.save_config()
        self.accept()

class MainWindow(QMainWindow):
    COLS = 4

    def __init__(self):
        super().__init__()
        self.setWindowTitle("My SoundPad")
        self.resize(1000, 720)
        base = self._resource_path("icon.png")
        if os.path.exists(base):
            self.setWindowIcon(QIcon(base))
        self.engine = AudioEngine()
        self.buttons = []
        self.tray = None
        self.autostart = False

        self.theme = "midnight"
        self.current_out_idx = None
        self.hotkey_pause = "f9"
        self.hotkey_stop = "f10"
        self.hotkey_next = "f11"
        self.hotkey_prev = "f12"
        self.hotkey_mute = "f8"

        self._build_ui()
        self._populate_devices()
        self._start_hotkeys()
        self._load_config()
        self.apply_theme()
        self._rebuild_grid()
        self._setup_tray()

    def _resource_path(self, name):
        if hasattr(sys, "_MEIPASS"):
            return os.path.join(sys._MEIPASS, name)
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), name)

    def _setup_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        icon = QIcon(self._resource_path("icon.png"))
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("My SoundPad")
        menu = QMenu()
        act_show = menu.addAction("Показать / Скрыть")
        act_show.triggered.connect(self.toggle_window)
        act_stop = menu.addAction("Стоп")
        act_stop.triggered.connect(self.engine.stop_all)
        menu.addSeparator()
        act_quit = menu.addAction("Выход")
        act_quit.triggered.connect(self._quit_app)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def toggle_window(self):
        if self.isVisible() and not self.isMinimized():
            self.hide()
        else:
            self.showNormal()
            self.raise_()
            self.activateWindow()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:  # клик по иконке
            self.toggle_window()

    def _quit_app(self):
        self.tray = None
        self.close()

    def _build_ui(self):
        central = QWidget(); central.setObjectName("Central")
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 18, 18, 14)
        root.setSpacing(14)

        header = QHBoxLayout()
        title_box = QVBoxLayout()
        title_box.setSpacing(1)
        title = QLabel("My SoundPad")
        title.setStyleSheet(f"color:#ffffff; font-size:22px; font-weight:800;")
        title_box.addWidget(title)
        sub = QLabel("Звуковая панель с горячими клавишами")
        sub.setObjectName("Sub")
        sub.setStyleSheet("color:#9fb8b4; font-size:12px;")
        title_box.addWidget(sub)
        header.addLayout(title_box)
        header.addStretch()
        btn_settings = QPushButton("⚙ Настройки")
        btn_settings.setObjectName("Tool")
        btn_settings.clicked.connect(self._open_settings)
        header.addWidget(btn_settings)
        root.addLayout(header)

        toolbar = QFrame()
        toolbar.setStyleSheet(
            f"QFrame{{background:{THEMES[self.theme]['panel']};"
            f"border:1px solid {THEMES[self.theme]['panel_border']};border-radius:14px;}}")
        tb = QHBoxLayout(toolbar)
        tb.setContentsMargins(14, 10, 14, 10)
        tb.setSpacing(12)

        lbl_vol = QLabel("Громкость")
        lbl_vol.setObjectName("Sub")
        tb.addWidget(lbl_vol)
        self.vol = QSlider(Qt.Horizontal)
        self.vol.setRange(0, 100); self.vol.setValue(80)
        self.vol.valueChanged.connect(lambda v: setattr(self.engine, "master_volume", v/100))
        tb.addWidget(self.vol, 1)
        self.lbl_volval = QLabel("80%")
        self.lbl_volval.setObjectName("Sub")
        self.lbl_volval.setMinimumWidth(40)
        tb.addWidget(self.lbl_volval)
        self.vol.valueChanged.connect(lambda v: self.lbl_volval.setText(f"{v}%"))

        self.btn_pause = QPushButton("Пауза")
        self.btn_pause.setObjectName("Pause")
        self.btn_pause.clicked.connect(self._toggle_pause)
        tb.addWidget(self.btn_pause)

        btn_stop = QPushButton("Стоп")
        btn_stop.setObjectName("Stop")
        btn_stop.clicked.connect(self.engine.stop_all)
        tb.addWidget(btn_stop)

        root.addWidget(toolbar)

        self.scroll = QScrollArea(); self.scroll.setWidgetResizable(True)
        self.gw = QWidget(); self.gw.setStyleSheet("background: transparent;")
        self.grid = QGridLayout(self.gw); self.grid.setSpacing(12)
        self.scroll.setWidget(self.gw)
        root.addWidget(self.scroll, 1)

        self.status = QLabel("Готов")
        self.status.setObjectName("Sub")
        root.addWidget(self.status)

    def _rebuild_grid(self):
        while self.grid.count():
            item = self.grid.takeAt(0)
            w = item.widget()
            if w is not None and w not in self.buttons:
                w.deleteLater()
        for i, b in enumerate(self.buttons):
            r, c = divmod(i, self.COLS)
            self.grid.addWidget(b, r, c)
        add_btn = QPushButton("+")
        add_btn.setObjectName("AddTile")
        add_btn.setMinimumHeight(92)
        add_btn.setToolTip("Добавить новый звук")
        add_btn.clicked.connect(self._add_sound)
        ri = len(self.buttons)
        r, c = divmod(ri, self.COLS)
        self.grid.addWidget(add_btn, r, c)
        self.grid.setRowStretch(r, 0)

    def _add_sound(self):
        f, _ = QFileDialog.getOpenFileName(self, "Добавить звук", "", "Аудио (*.wav *.mp3 *.flac *.ogg *.m4a)")
        if not f: return
        tile = GlassTile(self, self.engine, os.path.basename(f)[:22], path=f, hotkey=None)
        self.buttons.append(tile)
        self._rebuild_grid()
        self.save_config(quiet=True)
        self.status.setText(f"Добавлено: {os.path.basename(f)}")

    def remove_tile(self, tile):
        if tile in self.buttons:
            self.buttons.remove(tile)
        self._rebuild_grid()
        self.save_config(quiet=True)
        self.status.setText("Плитка удалена")

    def apply_theme(self):
        t = THEMES.get(self.theme, THEMES["midnight"])
        self.setStyleSheet(build_app_qss(t))
        for b in self.buttons:
            b.setStyleSheet(build_glass_qss(t))
        central = self.centralWidget()
        if central:
            central.setStyleSheet(build_app_qss(t))
        header_child = None
        for child in self.findChildren(QLabel):
            if child.text() == "My SoundPad":
                child.setStyleSheet("color:#ffffff; font-size:22px; font-weight:800;")
                header_child = child
                break

    def _populate_devices(self):
        try:
            for i, d in enumerate(sd.query_devices()):
                if d["max_output_channels"] > 0:
                    if self.current_out_idx is None:
                        self.current_out_idx = i
                    break
            if self.current_out_idx is not None:
                self.engine.set_device(self.current_out_idx)
        except Exception as e:
            print("devices:", e)

    def _open_settings(self):
        dlg = SettingsDialog(self, self.engine)
        dlg.exec()

    def _toggle_pause(self):
        paused = self.engine.toggle_pause()
        if paused:
            self.btn_pause.setObjectName("PauseActive")
            self.btn_pause.setText("Продолжить")
        else:
            self.btn_pause.setObjectName("Pause")
            self.btn_pause.setText("Пауза")
        self.btn_pause.style().unpolish(self.btn_pause)
        self.btn_pause.style().polish(self.btn_pause)

    def _start_hotkeys(self):
        def on_press(key):
            name = get_key_name(key)
            if self.hotkey_pause and name == self.hotkey_pause:
                self._toggle_pause(); return
            if self.hotkey_stop and name == self.hotkey_stop:
                self.engine.stop_all(); return
            for b in self.buttons:
                if b.hotkey and b.hotkey == name:
                    if b.path:
                        self.engine.play_file(b.path, volume=b.volume)
                    return
        self.listener = keyboard.Listener(on_press=on_press)
        self.listener.daemon = True
        self.listener.start()

    def save_config(self, quiet=False):
        data = {
            "buttons": [b.to_dict() for b in self.buttons],
            "settings": {
                "current_out_idx": self.current_out_idx,
                "hotkey_pause": self.hotkey_pause,
                "hotkey_stop": self.hotkey_stop,
                "hotkey_next": self.hotkey_next,
                "hotkey_prev": self.hotkey_prev,
                "hotkey_mute": self.hotkey_mute,
                "theme": self.theme
            }
        }
        with open(config_path(), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        if not quiet:
            self.status.setText(f"Сохранено: {config_path()}")

    def _load_config(self):
        cfg_path = config_path()
        if not os.path.exists(cfg_path):
            # миграция со старого места рядом с exe, если есть
            legacy = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), CONFIG_FILE)
            if os.path.exists(legacy):
                try:
                    os.replace(legacy, cfg_path)
                except Exception:
                    pass
            if not os.path.exists(cfg_path):
                self._rebuild_grid()
                return
        try:
            with open(cfg_path, encoding="utf-8") as f: data = json.load(f)
            if isinstance(data, list):
                buttons_data = data; settings = {}
            else:
                buttons_data = data.get("buttons", []); settings = data.get("settings", {})

            self.theme = settings.get("theme", self.theme)
            if self.theme not in THEMES: self.theme = "midnight"
            self.current_out_idx = settings.get("current_out_idx", self.current_out_idx)
            self.hotkey_pause = settings.get("hotkey_pause", self.hotkey_pause)
            self.hotkey_stop = settings.get("hotkey_stop", self.hotkey_stop)
            self.hotkey_next = settings.get("hotkey_next", self.hotkey_next)
            self.hotkey_prev = settings.get("hotkey_prev", self.hotkey_prev)
            self.hotkey_mute = settings.get("hotkey_mute", self.hotkey_mute)

            for var in ["hotkey_pause", "hotkey_stop", "hotkey_next", "hotkey_prev", "hotkey_mute"]:
                val = getattr(self, var)
                if val and val.startswith("Key."):
                    setattr(self, var, val.replace("Key.", ""))

            if self.current_out_idx is not None:
                self.engine.set_device(self.current_out_idx)

            for item in buttons_data:
                if item.get("path") is None:
                    continue
                tile = GlassTile(self, self.engine, item.get("label", "Звук"), path=item.get("path"))
                hk = item.get("hotkey")
                if hk and hk.startswith("Key."):
                    hk = hk.replace("Key.", "")
                tile.hotkey = hk
                tile.volume = float(item.get("volume", 1.0) or 1.0)
                if hk:
                    tile.lbl_hint.setText(f"⌨ {hk}")
                self.buttons.append(tile)
            self._rebuild_grid()
        except Exception as e:
            print("Ошибка загрузки конфига:", e)

    def closeEvent(self, e):
        if self.tray is not None and e.spontaneous():
            # клик по крестику → сворачиваем в трей
            e.ignore()
            self.hide()
            self.save_config(quiet=True)
            return
        self.save_config(quiet=True)
        self.engine.stop()
        try: self.listener.stop()
        except Exception: pass
        super().closeEvent(e)

def main():
    app = QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))
    w = MainWindow(); w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()