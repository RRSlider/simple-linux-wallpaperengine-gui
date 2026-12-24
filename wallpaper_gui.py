#!/usr/bin/env python3

import sys
import tempfile
import shlex
from pathlib import Path
from library_ui import LibraryUI, STYLE, icon
from compat import desktop_player, resolve, read, model_only_project, MODEL_NOTICE
import os
import glob
import json
import subprocess
import shutil
import re
import pathlib
import logging
import argparse

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from PyQt6.QtWidgets import (
    QApplication,
    QMainWindow,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QLineEdit,
    QCheckBox,
    QSlider,
    QComboBox,
    QListWidgetItem,
    QSystemTrayIcon,
    QMenu,
    QFrame,
    QSizePolicy,
    QStyle,
    QFileDialog,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QObject, QTimer, QUrl
from PyQt6.QtGui import QIcon, QPixmap, QAction, QDesktopServices
from process_manager import WallpaperProcessManager

CONFIG_FILE = (
    pathlib.Path(os.getenv("XDG_CONFIG_HOME", os.path.expanduser("~/.config")))
    / "linux-wallpaperengine-gui"
    / "wpe_gui_config.json"
)
LOCALE_DIR = (pathlib.Path(__file__).parent / "locales").absolute()

MACOS_DARK = """
QMainWindow { background-color: #1E1E1E; }
QWidget { color: #FFFFFF; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Helvetica Neue", Helvetica, sans-serif; font-size: 13px; }
#NavContainer { background-color: #262626; border-bottom: 1px solid #3A3A3A; }
QListWidget#Sidebar { background-color: transparent; border: none; outline: none; font-size: 13px; font-weight: 500; }
QListWidget#Sidebar::item { height: 32px; padding: 0 15px; margin: 9px 5px; border-radius: 6px; color: #9A9A9A; }
QListWidget#Sidebar::item:selected { background-color: #3A3A3A; color: #FFFFFF; }
QListWidget#Sidebar::item:hover:!selected { background-color: #2F2F2F; color: #FFFFFF; }
QFrame.Card { background-color: #2D2D2D; border: 1px solid #3A3A3A; border-radius: 10px; }
QLabel.CardTitle { font-weight: 600; font-size: 15px; color: #FFFFFF; margin-bottom: 8px; }
QLineEdit, QComboBox { background-color: #000000; border: 1px solid #3A3A3A; border-radius: 6px; padding: 4px 8px; color: #FFFFFF; selection-background-color: #0A84FF; min-height: 22px; }
QLineEdit:focus, QComboBox:focus { border: 1px solid #0A84FF; }
QComboBox::drop-down { border: none; }
QComboBox QAbstractItemView { background-color: #1E1E1E; border: 1px solid #3A3A3A; selection-background-color: #0A84FF; selection-color: #FFFFFF; color: #FFFFFF; outline: none; }
QPushButton { background-color: #0A84FF; color: white; border: none; border-radius: 3px; padding: 6px 16px; font-weight: 650; font-size: 13px; min-height: 20px; }
QPushButton:hover { background-color: #03447b; }
QPushButton:pressed { background-color: #0062CC; }
QPushButton#SecondaryButton { background-color: #3A3A3A; border: 1px solid #3A3A3A; color: #FFFFFF; }
QPushButton#SecondaryButton:hover { background-color: #222222; }
QPushButton#DangerButton { background-color: #FF453A; }
QPushButton#DangerButton:hover { background-color: #D0342C; }
QCheckBox { spacing: 8px; color: #FFFFFF; }
QCheckBox::indicator { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #666666; background: #2D2D2D; }
QCheckBox::indicator:checked { background: #0A84FF; border-color: #0A84FF; }
QSlider::groove:horizontal { border: 1px solid #3A3A3A; height: 5px; background: #3f7fcf; margin: 2px 0; border-radius: 2px; }
QSlider::handle:horizontal { background: #FFFFFF; border: 1px solid #5c5c5c; width: 18px; height: 18px; margin: -8px 0; border-radius: 9px; }
QListWidget#WallpaperGrid { background-color: transparent; border: none; outline: none; padding: 0px 0px 0px 0px; }
QListWidget#WallpaperGrid::item { background-color: #111111; border: 1px solid #3A3A3A; border-radius: 3px; margin: 15px; color: #FFFFFF; padding: 5px; }
QListWidget#WallpaperGrid::item:selected { background-color: #3A3A3A; border: 2px solid #0A84FF; color: #FFFFFF; }
QListWidget#WallpaperGrid::item:hover { background-color: #373737; border: 1px solid #4A4A4A; }
QScrollBar:vertical { border: none; background: transparent; width: 10px; margin: 0px; }
QScrollBar::handle:vertical { background: rgba(60, 150, 245, 0.75); min-height: 180px; border-radius: 5px; margin: 2px; }
QScrollBar::handle:vertical:hover { background: rgba(255, 255, 255, 0.2); }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0px; background: none; }
QScrollBar::up-arrow:vertical, QScrollBar::down-arrow:vertical { background: none; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
QLabel#PreviewBox { background-color: #1E1E1E; border: 1px solid #3A3A3A; border-radius: 16px; color: #666666; }
"""


class Worker(QObject):
    finished = pyqtSignal(object)

    def __init__(self, func, *args, **kwargs):
        super().__init__()
        self.func = func
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            result = self.func(*self.args, **self.kwargs)
        except Exception as exc:
            result = exc
        self.finished.emit(result)


class I18n:
    def __init__(self):
        self.locale_data = {}
        self.current_code = "en"
        self.available_languages = {
            "en": "English",
            "ru": "Русский",
            "de": "Deutsch",
            "uk": "Українська",
            "es": "Español",
            "fr": "Français",
        }

    def load(self, code):
        try:
            with open(
                os.path.join(LOCALE_DIR, f"{code}.json"), "r", encoding="utf-8"
            ) as f:
                self.locale_data = json.load(f)
            self.current_code = code
            return True
        except:
            return False

    def get(self, key, **kwargs):
        text = self.locale_data.get(key, key)
        if kwargs:
            return text.format(**kwargs)
        return text


class WallpaperChangeHandler(FileSystemEventHandler):
    def __init__(self, signal):
        self.signal = signal

    def on_any_event(self, event):
        if event.is_directory or event.event_type not in (
            "created",
            "deleted",
            "modified",
            "moved",
        ):
            return
        # Trigger update on file changes (creation, deletion, modification)
        self.signal.emit()


class LibraryWatcher(QObject):
    # Signal to notify the app that the library needs refreshing (debounced)
    library_changed = pyqtSignal()
    # Internal signal from worker thread
    _raw_change = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.observer = Observer()
        self.handler = WallpaperChangeHandler(self._raw_change)
        self.watched_paths = set()

        # Debounce timer
        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.setInterval(2000)  # Wait 2 seconds after last event
        self.timer.timeout.connect(self.library_changed.emit)

        self._raw_change.connect(self.on_raw_change)

    def on_raw_change(self):
        # Restart timer to debounce
        self.timer.start()

    def update_watches(self, directories):
        # efficiently update watches
        new_paths = set(directories)
        if new_paths == self.watched_paths:
            return

        if self.observer.is_alive():
            self.observer.stop()
            self.observer.join()

        self.observer = Observer()
        self.watched_paths = new_paths

        for d in directories:
            if os.path.isdir(d):
                try:
                    self.observer.schedule(self.handler, d, recursive=True)
                except Exception as e:
                    print(f"Failed to watch {d}: {e}")

        try:
            self.observer.start()
        except Exception as e:
            print(f"Failed to start observer: {e}")

    def stop(self):
        self.timer.stop()
        if self.observer.is_alive():
            self.observer.stop()
            self.observer.join()


class ClickableSlider(QSlider):
    def mousePressEvent(self, signal):

        if signal.button() == Qt.MouseButton.LeftButton:
            offset = 5
            value = QStyle.sliderValueFromPosition(
                self.minimum() - offset,
                self.maximum() + offset,
                signal.pos().x(),
                self.width(),
            )
            self.setValue(value)

        super().mousePressEvent(signal)


class WallpaperApp(LibraryUI, QMainWindow):
    def __init__(self):
        super().__init__()
        self.i18n = I18n()
        self.translatable_labels = []
        self.properties_data = {}
        self.load_config_data()
        self.i18n.load(self.config.get("current_language", "en"))
        self._ = self.i18n.get
        self.setWindowTitle(self._("app_title"))
        QApplication.setApplicationName("Simple Wallpaper Engine")
        QApplication.setApplicationDisplayName("Simple Wallpaper Engine")
        QApplication.setDesktopFileName("simple-wallpaper-engine")
        app_icon = QIcon(str(Path(__file__).with_name("simple-wallpaper-engine.svg")))
        QApplication.setWindowIcon(app_icon)
        self.setWindowIcon(app_icon)
        self.resize(936, 820)
        self.setMinimumSize(760, 590)
        self.jobs = {}
        self.quitting = False
        self.rescan = False
        self.prop_generation = 0
        self.pending_playback = None
        self.covers = {}
        self.manual_dirs = set(self.config.get("library_dirs", []))
        self.setup_ui()
        self.apply_theme()
        self.setup_tray()
        self.screens = self.detect_screens()
        for s in self.screens:
            self.screen_combo.addItem(s["name"], s)
        self.update_texts()

        # Setup file watcher for auto-refresh
        self.watcher = LibraryWatcher()
        self.watcher.library_changed.connect(self.on_library_changed_auto)

        self.start_scan()

        self.wallpaper_proc_manager = WallpaperProcessManager()
        self.wallpaper_watchdog = QTimer()
        self.wallpaper_watchdog.setInterval(1000)
        self.wallpaper_watchdog.timeout.connect(self.check_wallpaper_process)
        self.wallpaper_watchdog.start()

        self.sync_audio_controls()
        self.restore_last_wallpaper()

    def on_library_changed_auto(self):
        self.start_scan()

    def setup_control_page(self):
        layout = QVBoxLayout(self.page_control)
        layout.setContentsMargins(32, 32, 32, 32)
        layout.setSpacing(20)
        card_main = self.create_card(layout, "main_controls_frame")
        self.wp_id_input = QLineEdit()
        self.wp_id_input.textChanged.connect(self.on_wallpaper_id_changed)
        self.screen_combo = QComboBox()
        self.screen_combo.setEditable(True)
        self.add_form_row(card_main, "wallpaper_id_path_label", self.wp_id_input)
        self.add_form_row(card_main, "screen_label", self.screen_combo)
        h_layout = QHBoxLayout()
        h_layout.setSpacing(20)
        layout.addLayout(h_layout)
        card_audio = self.create_card(h_layout, "audio_frame")
        self.chk_silent = QCheckBox("silent_checkbox")
        self.chk_silent.clicked.connect(self.run_wallpaper)
        self.slider_volume = ClickableSlider(Qt.Orientation.Horizontal)
        self.slider_volume.setRange(0, 100)
        self.slider_volume.setValue(15)
        self.slider_volume.sliderReleased.connect(self.run_wallpaper)
        self.chk_no_automute = QCheckBox("no_automute_checkbox")
        self.chk_no_automute.clicked.connect(self.run_wallpaper)
        self.chk_no_proc = QCheckBox("no_audio_processing_checkbox")
        self.chk_no_proc.clicked.connect(self.run_wallpaper)
        l = card_audio.layout()
        l.addWidget(self.chk_silent)
        self.volume_label = self.create_label("volume_label")
        l.addWidget(self.volume_label)
        self.slider_volume.valueChanged.connect(self.value_labels)
        l.addWidget(self.slider_volume)
        l.addWidget(self.chk_no_automute)
        l.addWidget(self.chk_no_proc)
        self.web_audio = QCheckBox()
        self.idle_visuals = QCheckBox()
        self.web_audio.clicked.connect(self.run_wallpaper)
        self.idle_visuals.clicked.connect(self.run_wallpaper)
        self.chk_no_proc.toggled.connect(self.sync_audio_controls)
        l.addWidget(self.web_audio)
        l.addWidget(self.idle_visuals)
        card_perf = self.create_card(h_layout, "perf_frame")
        self.slider_fps = ClickableSlider(Qt.Orientation.Horizontal)
        self.slider_fps.setRange(10, 144)
        self.slider_fps.setValue(30)
        self.slider_fps.sliderReleased.connect(self.run_wallpaper)
        self.chk_mouse = QCheckBox("disable_mouse_checkbox")
        self.chk_mouse.clicked.connect(self.run_wallpaper)
        self.chk_parallax = QCheckBox("disable_parallax_checkbox")
        self.chk_parallax.clicked.connect(self.run_wallpaper)
        self.chk_fs_pause = QCheckBox("no_fullscreen_pause_checkbox")
        self.chk_fs_pause.clicked.connect(self.run_wallpaper)
        l = card_perf.layout()
        self.fps_label = self.create_label("fps_label")
        l.addWidget(self.fps_label)
        self.slider_fps.valueChanged.connect(self.value_labels)
        l.addWidget(self.slider_fps)
        l.addWidget(self.chk_mouse)
        l.addWidget(self.chk_parallax)
        l.addWidget(self.chk_fs_pause)
        card_adv = self.create_card(layout, "adv_frame")
        self.combo_scaling = QComboBox()
        # Default native scaling can clamp 16:9 edges on 16:10 screens.
        # Migrate the old implicit choice. Keep any explicit setting on reload.
        self.combo_scaling.addItems(["fill", "fit", "stretch", "default"])
        scale = self.config.get("scale", "fill")
        if scale != "default" or self.config.get("renderer_default") is True:
            self.combo_scaling.setCurrentText(scale)
        self.combo_scaling.currentTextChanged.connect(self.run_wallpaper)
        self.combo_clamp = QComboBox()
        self.combo_clamp.addItems(["clamp", "border", "repeat"])
        if "clamp" in self.config:
            self.combo_clamp.setCurrentText(self.config["clamp"])
        self.combo_clamp.currentTextChanged.connect(self.run_wallpaper)
        self.input_custom_args = QLineEdit()
        self.input_custom_args.setPlaceholderText("--layer bottom")

        self.combo_lang = QComboBox()
        self.combo_lang.currentTextChanged.connect(self.change_lang)

        self.add_form_row(card_adv, "language_label", self.combo_lang)
        self.add_form_row(card_adv, "scaling_label", self.combo_scaling)
        self.add_form_row(card_adv, "clamp_label", self.combo_clamp)
        # A normal window bypasses the KDE Wayland desktop players.
        self.chk_windowed_mode = None
        kde_wayland = os.getenv("WAYLAND_DISPLAY") and "KDE" in os.getenv(
            "XDG_CURRENT_DESKTOP", ""
        ).upper().split(":")
        if not kde_wayland:
            self.chk_windowed_mode = QCheckBox("windowed_mode_checkbox")
            self.chk_windowed_mode.clicked.connect(self.run_wallpaper)
            card_adv.layout().addWidget(self.chk_windowed_mode)

            self.lbl_kwin_hint = QLabel("kwin_hint")
            self.lbl_kwin_hint.setWordWrap(True)
            self.lbl_kwin_hint.setStyleSheet(
                "color: #888; font-size: 11px; margin-left: 24px; margin-bottom: 8px;"
            )
            self.lbl_kwin_hint.setVisible(False)
            self.chk_windowed_mode.toggled.connect(self.lbl_kwin_hint.setVisible)
            card_adv.layout().addWidget(self.lbl_kwin_hint)

        props_controls = QHBoxLayout()
        props_controls.setSpacing(10)
        props_controls.setContentsMargins(0, 0, 0, 0)
        self.properties_type = QLabel()
        self.properties_type.setMinimumWidth(120)
        self.properties_type.setStyleSheet("color: #A5A5A5;")
        self.properties_combo = QComboBox()
        self.properties_combo.setEditable(False)
        self.properties_combo.setSizePolicy(
            QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed
        )
        self.properties_combo.setMinimumWidth(280)
        self.properties_combo.addItem(self._("properties_select_placeholder"), None)
        self.properties_combo.currentIndexChanged.connect(self.on_property_selected)
        self.properties_value = QLineEdit()
        self.properties_value.setPlaceholderText(self._("property_value_placeholder"))
        self.properties_value.returnPressed.connect(self.apply_property_value)
        self.properties_value.setMinimumWidth(240)
        self.properties_value.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed
        )
        self.btn_load_props = QPushButton("load_properties_button")
        self.btn_load_props.clicked.connect(self.load_properties)
        self.btn_apply_prop = QPushButton("apply_property_button")
        self.btn_apply_prop.clicked.connect(self.apply_property_value)
        for btn in (self.btn_load_props, self.btn_apply_prop):
            btn.setMinimumWidth(120)
            btn.setMinimumHeight(32)
            btn.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)

        props_header = QHBoxLayout()
        props_label = self.create_label("set_property_label")
        props_header.addWidget(props_label)
        props_header.addStretch()
        props_header.addWidget(self.btn_load_props)
        props_header.addWidget(self.btn_apply_prop)
        card_adv.layout().addLayout(props_header)

        props_controls.addWidget(self.properties_combo)
        props_controls.addWidget(self.properties_type)
        props_controls.addWidget(self.properties_value, 1)
        card_adv.layout().addLayout(props_controls)
        self.add_form_row(card_adv, "Custom Arguments", self.input_custom_args)
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(12)
        layout.addLayout(btn_layout)
        self.btn_set = QPushButton("set_wallpaper_button")
        self.btn_set.clicked.connect(self.run_wallpaper)
        self.btn_set.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_set.setMinimumHeight(32)
        self.btn_show_log = QPushButton("show_log_button")
        self.btn_show_log.setObjectName("SecondaryButton")
        self.btn_show_log.clicked.connect(self.show_log_file)
        self.btn_show_log.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_show_log.setMinimumHeight(32)
        self.btn_stop = QPushButton("stop_button")
        self.btn_stop.setObjectName("DangerButton")
        self.btn_stop.clicked.connect(self.stop_wallpapers)
        self.btn_stop.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_stop.setMinimumHeight(32)
        btn_layout.addWidget(self.btn_set)
        btn_layout.addWidget(self.btn_show_log)
        btn_layout.addWidget(self.btn_stop)
        layout.addStretch()

    def create_label(self, text_key):
        lbl = QLabel(self._(text_key))
        self.translatable_labels.append((lbl, text_key))
        return lbl

    def create_card(self, parent_layout, title_key):
        frame = QFrame()
        frame.setProperty("class", "Card")
        vbox = QVBoxLayout(frame)
        vbox.setContentsMargins(20, 20, 20, 20)
        vbox.setSpacing(12)
        lbl = self.create_label(title_key)
        lbl.setProperty("class", "CardTitle")
        vbox.addWidget(lbl)
        parent_layout.addWidget(frame)
        return frame

    def add_form_row(self, card, label_key, widget):
        h = QHBoxLayout()
        l = self.create_label(label_key)
        h.addWidget(l)
        h.addWidget(widget)
        card.layout().addLayout(h)

    def apply_theme(self):
        self.setStyleSheet(MACOS_DARK + STYLE)

    def value_labels(self):
        for label, key, slider in [
            (self.volume_label, "volume_label", self.slider_volume),
            (self.fps_label, "fps_label", self.slider_fps),
        ]:
            label.setText(
                f"{self._(key).split(' (')[0].rstrip(':')}   {slider.value()}"
            )

    def update_texts(self):
        self.setWindowTitle(self._("app_title"))
        if hasattr(self, "tray_menu"):
            self.tray.setToolTip(self.windowTitle())
        self.switch_page(self.stack.currentIndex())
        self.only_favorites.setText(self._("favorites"))
        self.web_audio.setText(self._("react_output"))
        self.web_audio.setToolTip(self._("react_hint"))
        self.idle_visuals.setText(self._("idle_visuals"))
        self.idle_visuals.setToolTip(self._("idle_hint"))
        self.sorting_type.blockSignals(True)
        self.sorting_type.setItemText(0, self._("sort_title"))
        self.sorting_type.setItemText(1, self._("sort_date"))
        self.sorting_type.blockSignals(False)
        for btn, key in [
            (self.gear, "settings_tab"),
            (self.back, "local_library_tab"),
            (self.btn_scan, "scan_local_wallpapers_button"),
            (self.btn_select_folder, "select_folder_button"),
            (self.btn_reverse_sorted, "reverse_order"),
        ]:
            btn.setToolTip(self._(key))
            btn.setAccessibleName(self._(key))

        for widget, key in self.translatable_labels:
            widget.setText(self._(key))

        self.combo_lang.blockSignals(True)
        self.combo_lang.clear()
        for code, name in self.i18n.available_languages.items():
            self.combo_lang.addItem(name, code)
        self.combo_lang.setCurrentText(
            self.i18n.available_languages.get(self.i18n.current_code, "English")
        )
        self.combo_lang.blockSignals(False)
        self.btn_set.setText(self._("set_wallpaper_button"))
        self.btn_set_library.setText(self._("set_wallpaper_button"))
        if hasattr(self, "tray_menu"):
            show, quit_action = self.tray_menu.actions()
            show.setText(self._("show_window_tray_menu"))
            quit_action.setText(self._("exit_tray_menu"))
        self.btn_stop.setText(self._("stop_button"))
        self.btn_show_log.setText(self._("show_log_button"))
        self.chk_silent.setText(self._("silent_checkbox"))
        self.chk_no_automute.setText(self._("no_automute_checkbox"))
        self.chk_no_proc.setText(self._("no_audio_processing_checkbox"))
        self.chk_mouse.setText(self._("disable_mouse_checkbox"))
        self.chk_parallax.setText(self._("disable_parallax_checkbox"))
        self.chk_fs_pause.setText(self._("no_fullscreen_pause_checkbox"))
        if self.chk_windowed_mode is not None:
            self.chk_windowed_mode.setText(self._("windowed_mode_checkbox"))
            self.lbl_kwin_hint.setText(self._("kwin_hint"))
        self.btn_load_props.setText(self._("load_properties_button"))
        for check in (
            self.chk_silent,
            self.chk_no_automute,
            self.chk_no_proc,
            self.chk_mouse,
            self.chk_parallax,
            self.chk_fs_pause,
        ):
            check.setToolTip(check.text())
            check.setText(check.text().split(" (--")[0])
        self.btn_apply_prop.setText(self._("apply_property_button"))
        self.properties_combo.setItemText(0, self._("properties_select_placeholder"))
        self.properties_value.setPlaceholderText(self._("property_value_placeholder"))
        self.search_input.setPlaceholderText(self._("search_placeholder"))

        self.value_labels()
        self.update_player()

    def change_lang(self, text):
        code = self.combo_lang.currentData()
        if self.i18n.load(code):
            self.update_texts()
            self.config["current_language"] = code
            self.save_config()

    def submit(self, name, func, callback, *args):
        thread = QThread(self)
        worker = Worker(func, *args)
        self.jobs[name] = (thread, worker)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(callback)
        worker.finished.connect(thread.quit)
        worker.finished.connect(worker.deleteLater)
        thread.finished.connect(self.job_done)
        thread.finished.connect(thread.deleteLater)
        thread.start()

    def job_done(self):
        name = next(
            key for key, (thread, _) in self.jobs.items() if thread is self.sender()
        )
        del self.jobs[name]
        if self.quitting:
            if not self.jobs:
                QApplication.quit()
            return
        if name == "scan":
            self.btn_scan.setEnabled(True)
            self.btn_select_folder.setEnabled(True)
            if self.rescan:
                self.rescan = False
                self.start_scan()
        else:
            self.btn_load_props.setEnabled(
                self.backend(self.wp_id_input.text().strip()) != "legacy"
            )
            self.btn_apply_prop.setEnabled(self.btn_load_props.isEnabled())

    def start_scan(self):
        if self.quitting:
            return
        if "scan" in self.jobs:
            self.rescan = True
            return
        self.status_bar.showMessage(self._("status_searching_local"))
        self.btn_scan.setEnabled(False)
        self.btn_select_folder.setEnabled(False)
        self.submit("scan", self.scan_logic, self.scan_finished)

    def manual_scan(self):
        if "scan" in self.jobs:
            return
        directory = QFileDialog.getExistingDirectory(
            self, self._("select_folder_button")
        )
        if directory:
            self.manual_dirs.add(directory)
            self.config["library_dirs"] = sorted(self.manual_dirs)
            self.save_config()
            self.start_scan()

    def get_steam_workshop_dirs(self):
        workshop_dirs = set()
        base_paths = [
            os.path.expanduser("~/.local/share/Steam"),
            os.path.expanduser("~/.steam/steam"),
            os.path.expanduser("~/.var/app/com.valvesoftware.Steam/.local/share/Steam"),
            os.path.expanduser("~/.var/app/com.valvesoftware.Steam/.data/Steam"),
            os.path.expanduser("~/.var/app/com.valvesoftware.Steam/.steam/steam"),
        ]

        # Library folders from VDF
        lib_configs = [
            os.path.expanduser("~/.local/share/Steam/steamapps/libraryfolders.vdf"),
            os.path.expanduser("~/.steam/steam/steamapps/libraryfolders.vdf"),
            os.path.expanduser(
                "~/.var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps/libraryfolders.vdf"
            ),
        ]

        for cfg in lib_configs:
            if os.path.isfile(cfg):
                try:
                    with open(cfg, "r", encoding="utf-8") as f:
                        content = f.read()
                        # Simple regex to find paths in VDF
                        paths = re.findall(r'"path"\s+"([^"]+)"', content)
                        for p in paths:
                            if os.path.isdir(p):
                                base_paths.append(p)
                except:
                    pass

        # Deduplicate
        base_paths = list(set(base_paths))

        # Add Snap paths
        base_paths.extend(
            glob.glob(os.path.expanduser("~/snap/steam/*/.local/share/Steam"))
        )
        base_paths.extend(glob.glob(os.path.expanduser("~/snap/steam/*/.steam/steam")))

        for base in base_paths:
            if not os.path.exists(base):
                continue

            # Standard workshop path for Wallpaper Engine (ID: 431960)
            p_workshop = os.path.join(base, "steamapps/workshop/content/431960")
            if os.path.isdir(p_workshop):
                workshop_dirs.add(p_workshop)

            # Default assets
            p_presets = os.path.join(
                base, "steamapps/common/wallpaper_engine/assets/presets"
            )
            if os.path.isdir(p_presets):
                workshop_dirs.add(p_presets)

        # Fallback deep scan if nothing found
        if not workshop_dirs:
            try:
                # Limit search to home directory to avoid scanning whole system
                search_roots = [os.path.expanduser("~")]
                cmd = (
                    ["find"]
                    + search_roots
                    + ["-maxdepth", "6", "-type", "d", "-name", "431960"]
                )
                result = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    text=True,
                    stderr=subprocess.DEVNULL,
                    timeout=12,
                )
                if result.returncode == 0:
                    for line in result.stdout.splitlines():
                        if os.path.isdir(line):
                            workshop_dirs.add(line)
            except Exception as e:
                logging.error(f"Deep scan error: {e}")

        from compat import PROJECTS

        for folder in (PROJECTS / "myprojects", PROJECTS / "defaultprojects"):
            if folder.is_dir():
                workshop_dirs.add(str(folder))
        return workshop_dirs

    def scan_logic(self, manual_dir=None):
        workshop_dirs = self.get_steam_workshop_dirs()
        workshop_dirs.update(getattr(self, "manual_dirs", ()))
        is_append = manual_dir is not None
        if manual_dir:
            workshop_dirs.add(manual_dir)

        wallpapers = []
        seen = set()
        for root in sorted(workshop_dirs):
            try:
                candidates = [Path(root), *Path(root).iterdir()]
            except OSError:
                continue
            for path in candidates:
                try:
                    if not (path / "project.json").is_file():
                        continue
                    folder = path.resolve()
                    if folder in seen:
                        continue
                    data = json.loads(
                        (folder / "project.json").read_text(encoding="utf-8-sig")
                    )
                    if not isinstance(data, dict):
                        continue
                    key = folder.name if resolve(folder.name) == folder else str(folder)
                    wallpapers.append(
                        dict(
                            id=key,
                            title=str(data.get("title") or folder.name),
                            preview=data.get("preview"),
                            path=str(folder),
                            date=folder.stat().st_ctime,
                        )
                    )
                    seen.add(folder)
                except (OSError, ValueError, RuntimeError) as exc:
                    logging.warning("Skipping unavailable wallpaper %s (%s)", path, exc)
        return wallpapers, is_append, list(workshop_dirs)

    def scan_finished(self, result):
        if self.quitting:
            return
        if isinstance(result, Exception):
            self.status_bar.showMessage(str(result))
            return
        wallpapers, _, dirs = result
        self.watcher.update_watches(dirs)
        self.catalog = {w["id"]: w for w in wallpapers}
        self.covers = {}
        for key, w in self.catalog.items():
            folder = Path(w["path"]).resolve()
            if not isinstance(w.get("preview"), str):
                continue
            path = (folder / w["preview"]).resolve()
            if path.is_relative_to(folder) and path.is_file():
                pix = QPixmap(str(path))
                if not pix.isNull():
                    self.covers[key] = QIcon(
                        pix.scaled(
                            400,
                            300,
                            Qt.AspectRatioMode.KeepAspectRatio,
                            Qt.TransformationMode.SmoothTransformation,
                        )
                    )
        self.render_library()
        self.status_bar.showMessage(
            self._("double_click") if self.stack.currentIndex() else ""
        )

    def render_library(self):
        grid = self.list_wallpapers
        previous = self.wp_id_input.text()
        grid.blockSignals(True)
        grid.clear()
        by_date = self.sorting_type.currentIndex() == 1
        records = sorted(
            self.catalog.values(),
            key=lambda w: w.get("date", 0) if by_date else w["title"].casefold(),
            reverse=by_date != self.sort_reversed_state,
        )
        for w in records:
            item = QListWidgetItem(w["title"])
            item.setSizeHint(grid.gridSize())
            item.setToolTip(w["title"])
            item.setData(Qt.ItemDataRole.UserRole, w)
            if w["id"] in self.covers:
                item.setIcon(self.covers[w["id"]])
            grid.addItem(item)
            if w["id"] == previous:
                grid.setCurrentItem(item)
        grid.blockSignals(False)
        self.filter_wallpapers()
        self.update_player()

    def on_wallpaper_selected(self, item, *args):
        if item:
            self.wp_id_input.setText(item.data(Qt.ItemDataRole.UserRole)["id"])

    def filter_wallpapers(self, *args):
        query = self.search_input.text().strip().casefold()
        self.visible_keys.clear()
        for i in range(self.list_wallpapers.count()):
            item = self.list_wallpapers.item(i)
            key = item.data(Qt.ItemDataRole.UserRole)["id"]
            visible = (query in item.text().casefold() or query in key.casefold()) and (
                not self.only_favorites.isChecked() or key in self.favorites
            )
            item.setHidden(not visible)
            if visible:
                self.visible_keys.add(key)
        count = len(self.visible_keys)
        self.sync_library_actions()
        self.count_label.setText(
            str(count)
            if count == len(self.catalog)
            else f"{count} / {len(self.catalog)}"
        )

    def on_sort_change(self):
        self.config["sorting_type"] = ("Name", "Subscription Date")[self.sorting_type.currentIndex()]
        self.save_config()
        self.render_library()

    def reverse_sorted(self):
        self.sort_reversed_state = not self.sort_reversed_state
        self.btn_reverse_sorted.setIcon(
            icon("reverse" if self.sort_reversed_state else "sort")
        )
        self.config["reversed"] = self.sort_reversed_state
        self.on_sort_change()

    def on_property_selected(self):
        data = self.properties_combo.currentData()
        if not isinstance(data, dict):
            self.properties_type.setText("")
            self.properties_value.blockSignals(True)
            self.properties_value.clear()
            self.properties_value.blockSignals(False)
            return
        name = data.get("name", "")
        stored = self.properties_data.get(name, data)
        self.properties_type.setText(stored.get("type", ""))
        self.properties_value.blockSignals(True)
        self.properties_value.setText(stored.get("value", ""))
        self.properties_value.blockSignals(False)

    def apply_property_value(self):
        data = self.properties_combo.currentData()
        if not isinstance(data, dict):
            return
        value = self.properties_value.text().strip()
        if str(data.get("value", "")) == value:
            return
        data["value"] = value
        name = data.get("name", "")
        if name:
            self.properties_data[name] = data
        idx = self.properties_combo.currentIndex()
        self.properties_combo.setItemData(idx, data)
        self.run_wallpaper()

    def populate_properties_combo(self, props_dict):
        self.property_defaults = {}
        self.properties_combo.blockSignals(True)
        self.properties_combo.clear()
        self.properties_combo.addItem(self._("properties_select_placeholder"), None)
        self.properties_data = {}
        for name, data in props_dict.items():
            item = {
                "name": name,
                "value": data.get("value", ""),
                "sep": data.get("sep", "="),
                "type": data.get("type", ""),
            }
            self.properties_data[name] = item
            self.properties_combo.addItem(name, item)
        self.properties_combo.setCurrentIndex(0)
        self.properties_combo.blockSignals(False)
        self.on_property_selected()

    def normalize_property_value(self, value):
        if "," in value:
            value = re.sub(r"\s*,\s*", ",", value)
        return value

    def parse_properties_output(self, output):
        props = []

        text = output.strip()
        if text:
            try:
                parsed = json.loads(text)
            except Exception:
                parsed = None

            if parsed is None:
                start = text.find("{")
                end = text.rfind("}")
                if start != -1 and end != -1 and end > start:
                    try:
                        parsed = json.loads(text[start : end + 1])
                    except Exception:
                        parsed = None

            if isinstance(parsed, dict):
                for name, value in parsed.items():
                    props.append((str(name), str(value), "=", ""))
                return props
            if isinstance(parsed, list):
                for item in parsed:
                    if isinstance(item, dict):
                        name = (
                            item.get("name") or item.get("property") or item.get("key")
                        )
                        if name is None:
                            continue
                        value = item.get("value", "")
                        props.append((str(name), str(value), "=", ""))
                    elif isinstance(item, str):
                        props.append((item, "", "=", ""))
                if props:
                    return props

        lines = output.splitlines()
        current_name = None
        current_type = ""
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            if stripped.startswith("_") or " - " in stripped:
                parts = stripped.split(" - ", 1)
                if parts:
                    current_name = parts[0].strip()
                    current_type = parts[1].strip() if len(parts) > 1 else ""
                continue
            if stripped.startswith("Value:"):
                if current_name:
                    value = stripped.split("Value:", 1)[1].strip()
                    props.append((current_name, value, "=", current_type))
                    current_name = None
                    current_type = ""
                continue

        if props:
            return props

        for line in lines:
            line = line.strip()
            if not line:
                continue
            lower = line.lower()
            if lower.startswith("properties") or line.startswith("#"):
                continue
            if lower.startswith("running with") or lower.startswith("particle "):
                continue
            if lower.startswith("found user setting with script value"):
                continue
            if "=" in line:
                name, value = line.split("=", 1)
                sep = "="
            elif ":" in line:
                name, value = line.split(":", 1)
                sep = ":"
            else:
                parts = line.split(None, 1)
                name = parts[0]
                value = parts[1] if len(parts) > 1 else ""
                sep = "="
            name = name.strip()
            value = value.strip()
            if name:
                props.append((name, value, sep, ""))
        return props

    def list_properties_logic(self, wallpaper_id):
        cmd = ["linux-wallpaperengine", "-l", wallpaper_id]
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )
        timed_out = False
        try:
            stdout, stderr = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            timed_out = True
            proc.terminate()
            try:
                stdout, stderr = proc.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                proc.kill()
                stdout, stderr = proc.communicate()
        returncode = proc.returncode if proc.returncode is not None else 0
        combined = stdout or ""
        if stderr:
            combined = (combined + "\n" + stderr).strip()
        return returncode, combined, stderr or "", timed_out, wallpaper_id

    def load_properties(self):
        if "props" in self.jobs or self.quitting:
            return
        wallpaper_id = self.wp_id_input.text().strip()
        if not wallpaper_id:
            self.status_bar.showMessage(self._("status_error_empty_id"))
            return
        # Web properties, including preset overrides, come from the same
        # local metadata as playback. Do not launch the native property reader.
        try:
            source = resolve(wallpaper_id)
            if source:
                player = desktop_player(
                    ["linux-wallpaperengine", "--screen-root", "metadata", "--bg", wallpaper_id],
                    idle_visuals=self.idle_visuals.isChecked())
                if str(player[0]).endswith("/web-player"):
                    project = read(source)
                    if "dependency" in project and "preset" in project:
                        project = read(resolve(str(project["dependency"])))
                    definitions = project.get("general", {}).get("properties", {})
                    effective = json.loads(player[3])
                    items = {}
                    defaults = {}
                    overrides = self.explicit_properties()
                    for key, meta in definitions.items():
                        if not isinstance(meta, dict) or "value" not in meta or meta.get("type") == "text":
                            continue
                        fallback = str(effective.get(key, {}).get("value", meta["value"]))
                        entry = overrides.get(key)
                        defaults[key] = fallback
                        value = entry.get("value", fallback) if entry else fallback
                        items[key] = dict(value=str(value), type=meta.get("type", ""))
                    self.populate_properties_combo(items)
                    self.property_defaults = defaults
                    self.status_bar.showMessage(self._("status_properties_loaded").format(count=len(items)))
                    return
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            self.status_bar.showMessage(str(exc))
            return
        if not shutil.which("linux-wallpaperengine"):
            self.status_bar.showMessage("Error: linux-wallpaperengine not found")
            return
        self.status_bar.showMessage(self._("status_loading_properties"))
        self.btn_load_props.setEnabled(False)
        self.btn_apply_prop.setEnabled(False)
        self.request_generation = self.prop_generation
        self.submit(
            "props",
            self.list_properties_logic,
            self.load_properties_finished,
            wallpaper_id,
        )

    def load_properties_finished(self, result):
        if self.quitting or self.request_generation != self.prop_generation:
            return
        if isinstance(result, Exception):
            self.status_bar.showMessage(str(result))
            return
        returncode, stdout, stderr, timed_out, wallpaper_id = result
        if wallpaper_id != self.wp_id_input.text().strip():
            return
        if timed_out:
            self.status_bar.showMessage(self._("status_properties_none_timeout"))
            return
        if returncode != 0 and not timed_out:
            msg = stderr.strip() or "Unknown error"
            self.status_bar.showMessage(
                self._("status_properties_load_failed").format(error=msg)
            )
            return
        props = self.parse_properties_output(stdout)
        stored = self.config.get("properties_by_wallpaper", {}).get(wallpaper_id, {})
        merged = {}
        for name, value, sep, prop_type in props:
            data = {"name": name, "value": value, "sep": sep, "type": prop_type}
            if name in stored:
                data["value"] = stored[name].get("value", value)
            merged[name] = data
        if props:
            self.populate_properties_combo(merged)
        if props:
            if timed_out:
                self.status_bar.showMessage(
                    self._("status_properties_loaded_timeout").format(count=len(props))
                )
            else:
                self.status_bar.showMessage(
                    self._("status_properties_loaded").format(count=len(props))
                )
        else:
            if timed_out:
                self.status_bar.showMessage(self._("status_properties_none_timeout"))
            else:
                self.status_bar.showMessage(self._("status_properties_none"))

    def explicit_properties(self):
        defaults = getattr(self, "property_defaults", {})
        return {k: data for k, data in self.properties_data.items()
                if k not in defaults or defaults[k] != str(data.get("value", ""))}

    def run_wallpaper(self):
        if self.quitting:
            return
        if not shutil.which("linux-wallpaperengine"):
            from PyQt6.QtWidgets import QMessageBox

            QMessageBox.critical(
                self,
                "Error",
                "The backend 'linux-wallpaperengine' was not found in your PATH.\n\n"
                "Please install it first. See README.md for instructions.",
            )
            self.status_bar.showMessage("Error: linux-wallpaperengine not found")
            return

        cmd = ["linux-wallpaperengine"]
        screen_name = self.screen_combo.currentText()

        if self.chk_windowed_mode is not None and self.chk_windowed_mode.isChecked():
            geom = "0x0x1920x1080"
            found = next((s for s in self.screens if s["name"] == screen_name), None)
            if found:
                geom = f"{found['x']}x{found['y']}x{found['w']}x{found['h']}"
            cmd.extend(["--window", geom])
        else:
            cmd.extend(["--screen-root", screen_name])

        cmd.extend(["--bg", self.wp_id_input.text().strip()])
        if self.chk_silent.isChecked():
            cmd.append("--silent")
        elif (
            self.slider_volume.value() != 15
            or self.backend(self.wp_id_input.text().strip()) == "web"
        ):
            cmd.extend(["--volume", str(self.slider_volume.value())])
        if self.chk_no_automute.isChecked():
            cmd.append("--noautomute")
        if self.chk_no_proc.isChecked():
            cmd.append("--no-audio-processing")
        if self.slider_fps.value() != 30:
            cmd.extend(["--fps", str(self.slider_fps.value())])
        if self.chk_mouse.isChecked():
            cmd.append("--disable-mouse")
        if self.chk_parallax.isChecked():
            cmd.append("--disable-parallax")
        if self.chk_fs_pause.isChecked():
            cmd.append("--no-fullscreen-pause")
        scale = self.combo_scaling.currentText()

        if scale != "default":
            cmd.extend(["--scaling", scale])
        clamp = self.combo_clamp.currentText()

        if clamp != "clamp":
            cmd.extend(["--clamp", clamp])
        if hasattr(self, "properties_data"):
            for name, data in self.explicit_properties().items():
                value = self.normalize_property_value(str(data.get("value", "")))
                sep = data.get("sep", "=")
                cmd.extend(["--set-property", f"{name}{sep}{value}"])
        try:
            cmd.extend(shlex.split(self.input_custom_args.text()))
            self.launch(cmd, self.playback_settings())
        except (ValueError, OSError) as e:
            self.status_bar.showMessage(str(e))

    def backend(self, key):
        try:
            cmd = desktop_player(
                ["linux-wallpaperengine", "--screen-root", "display", "--bg", key]
            )
            if str(cmd[0]).endswith("/web-player"):
                return "web"
            if str(cmd[1]).endswith("/legacy.py"):
                return "legacy"
        except (ValueError, KeyError, TypeError, OSError, AttributeError, IndexError):
            pass
        return "native"

    def quick_mute(self):
        if not self.active_id or self.pending_playback:
            return
        cmd = list(self.active_cmd)
        c = dict(self.config["last_wallpaper"])
        c["silent"] = not c["silent"]
        if "--silent" in cmd:
            cmd.remove("--silent")
        if "--volume" in cmd:
            i = cmd.index("--volume")
            del cmd[i : i + 2]
        cmd.extend(["--silent"] if c["silent"] else ["--volume", str(c["volume"])])
        self.chk_silent.setChecked(c["silent"])
        self.launch(cmd, c)

    def launch(self, cmd, settings):
        key = settings["background_id"]
        if not key or (not resolve(key) and not Path(key).is_file()):
            self.status_bar.showMessage(self._("project_json_not_found"))
            return
        if settings["screen"] not in {screen["name"] for screen in self.screens}:
            self.status_bar.showMessage(self._("status_error_screen_not_selected"))
            return
        try:
            player = desktop_player(cmd, settings.get("web_audio", False), settings.get("idle_visuals", False))
            local = resolve(key)
            if (local and model_only_project(local) and not str(player[1]).endswith("/legacy.py")):
                raise ValueError(MODEL_NOTICE)
            if not shutil.which(str(player[0])):
                raise ValueError("Player unavailable")
        except (
            ValueError,
            TypeError,
            KeyError,
            OSError,
            IndexError,
            AttributeError,
        ) as e:
            self.status_bar.showMessage(str(e))
            return
        if self.pending_playback and cmd == self.pending_playback[0]:
            return
        clean = self.stop_wallpapers()
        try:
            self.wallpaper_proc_manager.web_audio = settings.get("web_audio", False)
            self.wallpaper_proc_manager.idle_visuals = settings.get("idle_visuals", False)
            proc = self.wallpaper_proc_manager.start(cmd)
        except Exception as e:
            self.status_bar.showMessage(str(e))
            return
        self.pending_playback = (cmd, settings, proc)
        self.status_bar.showMessage(self._("starting" if clean else "stop_error"))
        wait = 4000 if str(player[1]).endswith("/legacy.py") else 850
        QTimer.singleShot(wait, lambda: self.commit_playback(proc))

    def commit_playback(self, proc):
        if (
            not self.pending_playback
            or self.pending_playback[2] is not proc
            or proc.poll() is not None
        ):
            return
        cmd, c, _ = self.pending_playback
        self.pending_playback = None
        self.active_cmd = cmd
        self.active_id = c["background_id"]
        self.config["scale"] = c.pop("scale", self.config.get("scale", "fill"))
        self.config["renderer_default"] = self.config["scale"] == "default"
        self.config["clamp"] = c.pop("clamp", self.config.get("clamp", "clamp"))
        props = c.pop("properties", None)
        if props is not None:
            self.config.setdefault("properties_by_wallpaper", {})[self.active_id] = (
                props
            )
        self.config["last_wallpaper"] = c
        self.update_player()
        if self.status_bar.currentMessage() != self._("stop_error"):
            self.status_bar.showMessage(
                self._("double_click") if self.stack.currentIndex() else ""
            )
        self.save_config()

    def show_log_file(self):
        log_path = self.wallpaper_proc_manager.log_path()
        if not log_path.exists():
            self.status_bar.showMessage("Log file not found.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(log_path)))

    def stop_wallpapers(self):
        self.pending_playback = None
        self.active_id = ""
        self.update_player()
        if self.wallpaper_proc_manager.is_running():
            if not self.wallpaper_proc_manager.stop(timeout=2):
                self.status_bar.showMessage(self._("stop_error"))
                return False
        self.status_bar.showMessage(self._("status_all_stopped"))
        return True

    def check_wallpaper_process(self):
        result = self.wallpaper_proc_manager.check()
        if result is None:
            return
        self.active_id = ""
        self.pending_playback = None
        self.update_player()
        if result["expected"]:
            return
        returncode = result["returncode"]
        if returncode == 0:
            msg = "Wallpaper process exited."
        else:
            msg = f"Wallpaper process crashed (code {returncode})."
        if result["log_path"]:
            msg = f"{msg} Log: {result['log_path']}"
        self.status_bar.showMessage(msg)
        if hasattr(self, "tray") and self.tray.isVisible():
            self.tray.showMessage("Wallpaper Engine", msg)

    def restore_last_wallpaper(self):
        c = self.config.get("last_wallpaper", {})
        if not c:
            return
        self.wp_id_input.setText(str(c.get("background_id", "")))
        self.screen_combo.setCurrentText(c.get("screen", ""))
        self.web_audio.setChecked(c.get("web_audio", False))
        self.idle_visuals.setChecked(c.get("idle_visuals", False))
        self.chk_silent.setChecked(c.get("silent", False))
        self.slider_volume.setValue(c.get("volume", 15))
        self.chk_no_automute.setChecked(c.get("noautomute", False))
        self.chk_no_proc.setChecked(c.get("no-audio-processing", False))
        self.slider_fps.setValue(c.get("fps", 30))
        self.chk_mouse.setChecked(c.get("disable-mouse", False))
        self.chk_parallax.setChecked(c.get("disable-parallax", False))
        self.chk_fs_pause.setChecked(c.get("no-fullscreen-pause", False))
        self.input_custom_args.setText(c.get("custom_args", ""))
        if self.chk_windowed_mode is not None:
            self.chk_windowed_mode.setChecked(c.get("windowed_mode", False))
        self.run_wallpaper()

    def detect_screens(self):
        screens = []
        try:
            res = subprocess.run(["xrandr", "--query"], capture_output=True, text=True)

            pattern = re.compile(
                r"^(\S+)\s+connected\s+(?:primary\s+)?(\d+)x(\d+)\+(\d+)\+(\d+)"
            )

            for line in res.stdout.splitlines():
                match = pattern.match(line)
                if match:
                    name, w, h, x, y = match.groups()
                    screens.append({"name": name, "w": w, "h": h, "x": x, "y": y})
        except Exception as e:
            logging.error(f"Screen detection error: {e}")

        if not screens:
            screens = [{"name": "eDP-1", "w": "1920", "h": "1080", "x": "0", "y": "0"}]

        return screens

    def load_config_data(self):
        self.config = {}

        # Ensure config directory exists
        try:
            CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            logging.error(f"Failed to create config directory: {e}")

        # Migration: Check for old config in current working directory
        old_config_path = pathlib.Path(__file__).parent / "wpe_gui_config.json"
        if old_config_path.exists() and not CONFIG_FILE.exists():
            logging.info(f"Migrating config from {old_config_path} to {CONFIG_FILE}")
            try:
                shutil.move(str(old_config_path), str(CONFIG_FILE))
            except Exception as e:
                logging.error(f"Migration failed: {e}")

        if os.path.exists(CONFIG_FILE):
            logging.info("Attempting to read config from: %s", CONFIG_FILE)
            try:
                with open(CONFIG_FILE, "r") as f:
                    self.config = json.load(f)
            except Exception as e:
                logging.info("Failed to open config with error %s", e)
        if not isinstance(self.config, dict):
            self.config = {}
        # Older or interrupted profiles may have valid JSON with invalid fields.
        # Keep independent settings and avoid passing invalid types to Qt.
        c = self.config
        for key in ("favorites", "library_dirs"):
            items = c.get(key)
            if key in c:
                c[key] = [v for v in items if isinstance(v, str) and v] if isinstance(items, list) else []
        for key in ("scale", "clamp", "sorting_type"):
            if not isinstance(c.get(key), str):
                c.pop(key, None)
        if c.get("current_language") not in tuple(self.i18n.available_languages):
            c.pop("current_language", None)
        if not isinstance(c.get("reversed"), bool):
            c.pop("reversed", None)
        props = c.get("properties_by_wallpaper")
        clean = {}
        if isinstance(props, dict):
            for project, entries in props.items():
                if not isinstance(entries, dict):
                    continue
                clean[project] = {
                    key: dict(entry, value=str(entry["value"]))
                    for key, entry in entries.items()
                    if isinstance(entry, dict) and isinstance(entry.get("value"), (str, bool, float, int))
                    and isinstance(entry.get("type", ""), str)
                    and isinstance(entry.get("sep", "="), str)
                }
        c["properties_by_wallpaper"] = clean
        saved = c.get("last_wallpaper")
        if not isinstance(saved, dict) or not isinstance(saved.get("background_id"), (str, int)):
            c.pop("last_wallpaper", None)
        else:
            saved["background_id"] = str(saved["background_id"])
            for key in ("screen", "custom_args"):
                if not isinstance(saved.get(key), str):
                    saved.pop(key, None)
            for key, low, high in (("fps", 10, 144), ("volume", 0, 100)):
                if type(saved.get(key)) is not int or not low <= saved[key] <= high:
                    saved.pop(key, None)
            for key in ("silent", "noautomute", "web_audio", "idle_visuals", "disable-mouse",
                        "disable-parallax", "no-fullscreen-pause", "no-audio-processing", "windowed_mode"):
                if not isinstance(saved.get(key), bool):
                    saved.pop(key, None)

    def apply_config_ui(self):
        pass

    def sync_audio_controls(self, *_):
        key = self.wp_id_input.text().strip()
        web = bool(key) and self.backend(key) == "web"
        self.web_audio.setEnabled(web and not self.chk_no_proc.isChecked())
        self.idle_visuals.setEnabled(web and key in ("923576681", "1081733658"))

    def on_wallpaper_id_changed(self):
        self.prop_generation += 1
        wallpaper_id = self.wp_id_input.text().strip()
        stored = self.config.get("properties_by_wallpaper", {}).get(wallpaper_id, {})
        self.populate_properties_combo(stored)
        self.update_player()
        kind = self.backend(wallpaper_id)
        self.slider_volume.setEnabled(kind != "legacy")
        self.chk_silent.setEnabled(kind != "legacy")
        self.chk_fs_pause.setEnabled(kind == "native")
        self.chk_no_automute.setEnabled(kind == "native")
        if kind == "legacy" and self.slider_fps.maximum() > 60:
            self.nonlegacy_fps = self.slider_fps.value()
            self.slider_fps.setMaximum(60)
        elif kind != "legacy" and self.slider_fps.maximum() == 60:
            self.slider_fps.setMaximum(144)
            self.slider_fps.setValue(self.nonlegacy_fps)
        self.chk_no_proc.setEnabled(kind != "legacy")
        self.sync_audio_controls()
        self.chk_parallax.setEnabled(kind != "legacy")
        for control in (
            self.combo_clamp,
            self.combo_scaling,
            self.btn_load_props,
            self.btn_apply_prop,
        ):
            control.setEnabled(
                kind == "native"
                if control in (self.combo_clamp, self.combo_scaling)
                else kind != "legacy" and "props" not in self.jobs
            )

    def playback_settings(self):
        settings = {
            "background_id": self.wp_id_input.text().strip(),
            "screen": self.screen_combo.currentText(),
            "silent": self.chk_silent.isChecked(),
            "volume": self.slider_volume.value(),
            "web_audio": self.web_audio.isChecked(),
            "idle_visuals": self.idle_visuals.isChecked(),
            "noautomute": self.chk_no_automute.isChecked(),
            "no-audio-processing": self.chk_no_proc.isChecked(),
            "fps": self.slider_fps.value(),
            "disable-mouse": self.chk_mouse.isChecked(),
            "disable-parallax": self.chk_parallax.isChecked(),
            "no-fullscreen-pause": self.chk_fs_pause.isChecked(),
            "custom_args": self.input_custom_args.text(),
        }
        if self.chk_windowed_mode is not None:
            settings["windowed_mode"] = self.chk_windowed_mode.isChecked()
        settings["scale"] = self.combo_scaling.currentText()
        settings["clamp"] = self.combo_clamp.currentText()
        settings["properties"] = {
            name: {key: data.get(key, "") for key in ("value", "sep", "type")}
            for name, data in self.explicit_properties().items()
        }
        return settings

    def save_config(self):
        temp = None
        try:
            CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                "w", dir=CONFIG_FILE.parent, delete=False
            ) as f:
                temp = Path(f.name)
                json.dump(self.config, f, indent=4)
                f.flush()
                os.fsync(f.fileno())
            temp.replace(CONFIG_FILE)
        except OSError as e:
            self.status_bar.showMessage(str(e))
        finally:
            if temp:
                temp.unlink(missing_ok=True)

    def show_manager(self):
        if self.isMinimized():
            self.setWindowState(self.windowState() & ~Qt.WindowState.WindowMinimized)
        self.show()
        self.raise_()
        self.activateWindow()

    def on_tray_activated(self, reason):
        activation = QSystemTrayIcon.ActivationReason
        if reason in (activation.Trigger, activation.DoubleClick):
            self.show_manager()

    def setup_tray(self):
        self.tray = QSystemTrayIcon(QApplication.instance())
        self.tray.setIcon(self.windowIcon())
        self.tray.setToolTip(self.windowTitle())
        self.tray_menu = QMenu()
        a_show = QAction(self._("show_window_tray_menu"), self)
        a_show.triggered.connect(self.show_manager)
        self.tray.activated.connect(self.on_tray_activated)
        a_exit = QAction(self._("exit_tray_menu"), self)
        a_exit.triggered.connect(self.quit_app)
        self.tray_menu.addAction(a_show)
        self.tray_menu.addAction(a_exit)

        self.tray.setContextMenu(self.tray_menu)
        self.tray.show()

    def closeEvent(self, event):
        if self.tray.isVisible():
            self.hide()
            event.ignore()
        else:
            self.quit_app()

    def quit_app(self):
        self.quitting = True
        self.hide()
        self.watcher.stop()
        self.stop_wallpapers()
        if not self.jobs:
            QApplication.quit()


if __name__ == "__main__":
    logging.basicConfig(format="[%(asctime)s] [%(levelname)s]:  %(message)s")
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    window = WallpaperApp()
    parser = argparse.ArgumentParser(
        description="A simple gui for linux-wallpaperengine"
    )
    parser.add_argument(
        "--background", action="store_true", help="Start the GUI minimized to the tray"
    )
    args = parser.parse_args()
    if not args.background:
        window.show()
    sys.exit(app.exec())
