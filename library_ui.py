"""Library view and compact desktop controls."""

from functools import lru_cache
from PyQt6.QtCore import Qt, QSize, QRectF, QRect, pyqtSignal
from PyQt6.QtGui import (
    QColor,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QShortcut,
    QKeySequence,
)
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (
    QWidget,
    QFrame,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QLineEdit,
    QComboBox,
    QListWidget,
    QStyledItemDelegate,
    QStyle,
    QScrollArea,
    QStackedWidget,
)

paths = {
    "gear": "M10 2h4l.6 2.6 2 .9 2.4-1.3 2.8 3-1.4 2.3.8 2 2.1.5v3l-2.6.7-.9 1.8 1.1 2-3 2.2-2.1-1.4-2 .7-.5 2h-3.5l-.6-2.5-2-.9-2.2 1.1-2.6-2.8 1.3-2.3-.7-2-2.3-.6V10l2.5-.6.9-2-1.1-2 3-2.4 2.2 1.5 1.6-.6Z M16 12a4 4 0 1 1-8 0 4 4 0 1 1 8 0",
    "folder": "M2 6q0-2 2-2h6l2 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2Z M12 10v7m-3.5-3.5h7",
    "refresh": "M20 10a8 8 0 1 0-1 7M20 4v6h-6",
    "back": "M20 12H4m7-7-7 7 7 7",
    "star": "M12 2l3.1 6.5 7 1-5 5 1.2 7-6.3-3.4-6.3 3.4 1.2-7-5-5 7-1Z",
    "muted": "M3 9h4l5-5v16l-5-5H3Z M16 9l6 6m0-6-6 6",
    "sound": "M3 9h4l5-5v16l-5-5H3Z M16 8q4 4 0 8m3-11q6 7 0 14",
    "search": "M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0m-2 5 6 6",
    "sort": "M5 5h15m-10 6h10m-6 6h6M5 10v11l-3-3m3 3 3-3",
    "reverse": "M10 7h10m-6 6h6M5 19h15M5 14V3L2 6m3-3 3 3",
    "photo": "M3 5h18v14H3ZM3 16l6-6 5 5 3-3 4 4M16 8h.1",
}


@lru_cache(None)
def icon(name, color="#dce2ef"):
    fill = color if color == "#ffc760" else "none"
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path fill="{fill}" stroke="{color}" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" d="{paths[name]}"/></svg>'
    pix = QPixmap(48, 48)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)


def tool(name, title, callback):
    btn = QPushButton(icon(name), "")
    btn.setObjectName("Tool")
    btn.setIconSize(QSize(20, 20))
    btn.setFixedSize(38, 38)
    btn.setToolTip(title)
    btn.setAccessibleName(title)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    btn.clicked.connect(callback)
    return btn


STYLE = """
QMainWindow, QWidget#Shell { background:#171a21; }
QWidget { color:#e7ebf3; font-size:14px; }
#NavContainer, #Player { background:#1e232d; border:none; }
QLabel#Heading {font-size:21px;font-weight:700;}
QLabel#Count {color:#aab7cc;font-weight:600;}
QLabel#Playing {color:#72dbc1;font-size:12px;font-weight:600;}
QLabel#Title {font-size:15px;font-weight:600;}
QPushButton {background:#4279db; border-radius:7px; padding:8px 15px; font-size:14px;}
QPushButton#Tool, QPushButton#SecondaryButton {background:#2a303d; padding:0 10px;}
QPushButton#Tool {padding:0;}
QPushButton#Tool:hover, QPushButton#SecondaryButton:hover {background:#39465b;}
QPushButton#SecondaryButton:checked {background:#3c4860;color:#ffdb85;}
QPushButton:disabled {background:#2a303d;color:#96a4bc;} QCheckBox:disabled {color:#96a4bc;}
QPushButton:focus {border:1px solid #84b6ff;}
QLineEdit, QComboBox {background:#252b37;border:1px solid #373f4f;border-radius:7px;padding:5px 10px;}
QLineEdit:focus, QComboBox:focus {border:1px solid #659ffd;}
QListWidget#WallpaperGrid, QScrollArea {background:transparent;border:none;}
QStatusBar {background:#171a21;color:#b9c6da;}
QStatusBar::item {border:none;}
QFrame.Card {background:#202632;border:1px solid #343c4b;}
QLabel.CardTitle {font-size:16px;}
QToolTip {background:#252b37;color:white;border:1px solid #62708a;padding:4px;}
"""


class Cover(QStyledItemDelegate):
    def __init__(self, grid, owner):
        super().__init__(grid)
        self.owner = owner

    def paint(self, p, opt, index):
        data = index.data(Qt.ItemDataRole.UserRole)
        key = data["id"]
        selected = bool(opt.state & QStyle.StateFlag.State_Selected)
        hover = bool(opt.state & QStyle.StateFlag.State_MouseOver)
        r = opt.rect.adjusted(6, 6, -6, -6)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(r), 10, 10)
        p.fillPath(
            shape, QColor("#304568" if selected else "#30394a" if hover else "#222935")
        )
        p.setClipPath(shape)
        image = r.adjusted(0, 0, 0, -42)
        cover = index.data(Qt.ItemDataRole.DecorationRole)
        if cover:
            pix = cover.pixmap(400, 300)
            scale = min(pix.width() / image.width(), pix.height() / image.height())
            src = QRect(0, 0, int(image.width() * scale), int(image.height() * scale))
            src.moveCenter(pix.rect().center())
            p.drawPixmap(image, pix, src)
        else:
            icon("photo").paint(
                p, image.center().x() - 15, image.center().y() - 15, 30, 30
            )
        if key in self.owner.favorites:
            badge = QRect(image.right() - 35, image.y() + 7, 28, 28)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(10, 14, 21, 210))
            p.drawEllipse(badge)
            icon("star", "#ffc760").paint(p, badge.adjusted(5, 5, -5, -5))
        if key == self.owner.active_id:
            p.setPen(QPen(QColor("#11232b"), 2))
            p.setBrush(QColor("#68ebc5"))
            p.drawEllipse(image.left() + 12, image.top() + 12, 12, 12)
        p.setPen(QColor("#f0f3fa"))
        text = p.fontMetrics().elidedText(
            index.data(), Qt.TextElideMode.ElideRight, r.width() - 20
        )
        p.drawText(
            r.adjusted(10, image.height(), -10, 0), Qt.AlignmentFlag.AlignVCenter, text
        )
        p.setClipping(False)
        if selected:
            p.setPen(QPen(QColor("#79afff"), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(shape)
        p.restore()


class WallpaperGrid(QListWidget):
    """Handle activation in the grid, including the numeric keypad."""

    enterPressed = pyqtSignal(object)

    def keyPressEvent(self, event):
        if (event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter)
                and event.modifiers() in (Qt.KeyboardModifier.NoModifier,
                                          Qt.KeyboardModifier.KeypadModifier)):
            item = self.currentItem()
            if item is not None and not item.isHidden() and not event.isAutoRepeat():
                self.enterPressed.emit(item)
            event.accept()
            return
        super().keyPressEvent(event)


class LibraryUI:
    def setup_ui(self):
        self.active_id = ""
        self.catalog = {}
        self.visible_keys = set()
        self.favorites = set(self.config.get("favorites", []))
        shell = QWidget()
        shell.setObjectName("Shell")
        self.setCentralWidget(shell)
        layout = QVBoxLayout(shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        header = QFrame()
        header.setObjectName("NavContainer")
        row = QHBoxLayout(header)
        row.setContentsMargins(24, 14, 24, 14)
        row.setSpacing(10)
        self.back = tool(
            "back", self._("local_library_tab"), lambda: self.switch_page(1)
        )
        self.brand = QLabel()
        self.brand.setPixmap(self.windowIcon().pixmap(33, 33))
        self.heading = QLabel()
        self.heading.setObjectName("Heading")
        self.count_label = QLabel()
        self.count_label.setMinimumWidth(98)
        self.count_label.setObjectName("Count")
        self.btn_scan = tool(
            "refresh", self._("scan_local_wallpapers_button"), self.start_scan
        )
        self.btn_select_folder = tool(
            "folder", self._("select_folder_button"), self.manual_scan
        )
        self.gear = tool("gear", self._("settings_tab"), lambda: self.switch_page(0))
        row.addWidget(self.back)
        row.addWidget(self.brand)
        row.addWidget(self.heading)
        row.addWidget(self.count_label)
        row.addStretch()
        for btn in (self.btn_select_folder, self.btn_scan, self.gear):
            row.addWidget(btn)
        layout.addWidget(header)
        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        self.page_control = QWidget()
        self.setup_control_page()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        self.page_control.setObjectName("Shell")
        scroll.setWidget(self.page_control)
        self.stack.addWidget(scroll)
        self.page_library = QWidget()
        self.setup_library_page()
        self.stack.addWidget(self.page_library)
        self.status_bar = self.statusBar()
        self.status_bar.setSizeGripEnabled(False)
        for key, func in [
            ("Ctrl+,", lambda: self.switch_page(0)),
            ("Esc", lambda: self.switch_page(1)),
            ("Ctrl+F", self.focus_search),
        ]:
            QShortcut(QKeySequence(key), self, activated=func)
        self.switch_page(1)

    def focus_search(self):
        self.switch_page(1)
        self.search_input.setFocus()
        self.search_input.selectAll()

    def switch_page(self, row):
        self.stack.setCurrentIndex(row)
        self.heading.setText(self._("local_library_tab" if row else "settings_tab"))
        self.status_bar.showMessage(self._("double_click") if row else "")
        self.brand.setVisible(bool(row))
        self.back.setVisible(not row)
        for widget in (
            self.gear,
            self.btn_scan,
            self.btn_select_folder,
            self.count_label,
        ):
            widget.setVisible(bool(row))

    def setup_library_page(self):
        box = QVBoxLayout(self.page_library)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(0)
        tools = QHBoxLayout()
        tools.setContentsMargins(24, 18, 24, 12)
        tools.setSpacing(10)
        self.search_input = QLineEdit()
        self.search_input.setClearButtonEnabled(True)
        self.search_input.addAction(
            icon("search"), QLineEdit.ActionPosition.LeadingPosition
        )
        self.search_input.textChanged.connect(self.filter_wallpapers)
        self.search_input.setFixedHeight(38)
        tools.addWidget(self.search_input, 1)
        self.only_favorites = QPushButton(icon("star"), self._("favorites"))
        self.only_favorites.setObjectName("SecondaryButton")
        self.only_favorites.setCheckable(True)
        self.only_favorites.toggled.connect(self.filter_wallpapers)
        self.sorting_type = QComboBox()
        self.sorting_type.addItems(["Name", "Subscription Date"])
        self.sorting_type.setCurrentText(self.config.get("sorting_type", "Name"))
        self.sort_reversed_state = self.config.get("reversed", False)
        self.sorting_type.currentTextChanged.connect(self.on_sort_change)
        self.btn_reverse_sorted = tool(
            "reverse" if self.sort_reversed_state else "sort",
            self._("reverse_order"),
            self.reverse_sorted,
        )
        for widget in (self.only_favorites, self.sorting_type, self.btn_reverse_sorted):
            widget.setFixedHeight(38)
            tools.addWidget(widget)
        box.addLayout(tools)
        grid = self.list_wallpapers = WallpaperGrid()
        grid.setObjectName("WallpaperGrid")
        grid.setViewMode(QListWidget.ViewMode.IconMode)
        grid.setMovement(QListWidget.Movement.Static)
        grid.setResizeMode(QListWidget.ResizeMode.Adjust)
        grid.setVerticalScrollMode(QListWidget.ScrollMode.ScrollPerPixel)
        grid.setGridSize(QSize(216, 178))
        grid.setUniformItemSizes(True)
        grid.setMouseTracking(True)
        grid.setItemDelegate(Cover(grid, self))
        grid.currentItemChanged.connect(self.on_wallpaper_selected)
        grid.itemClicked.connect(self.on_wallpaper_selected)
        grid.itemDoubleClicked.connect(self.apply_item)
        grid.enterPressed.connect(self.apply_item)
        gallery = QHBoxLayout()
        gallery.setContentsMargins(18, 0, 6, 12)
        gallery.addWidget(grid)
        box.addLayout(gallery, 1)
        bar = QFrame()
        bar.setObjectName("Player")
        row = QHBoxLayout(bar)
        row.setContentsMargins(24, 14, 24, 14)
        row.setSpacing(12)
        self.thumb = QLabel()
        self.thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.thumb.setFixedSize(58, 46)
        row.addWidget(self.thumb)
        titles = QVBoxLayout()
        self.live = QLabel()
        self.live.setObjectName("Playing")
        self.playing = QLabel()
        self.playing.setTextFormat(Qt.TextFormat.PlainText)
        self.playing.setObjectName("Title")
        titles.addWidget(self.live)
        titles.addWidget(self.playing)
        row.addLayout(titles, 1)
        self.mute = tool("sound", self._("silent_checkbox"), self.quick_mute)
        self.favorite = tool("star", self._("favorites"), self.toggle_favorite)
        self.btn_set_library = QPushButton()
        self.btn_set_library.setFixedHeight(38)
        self.btn_set_library.clicked.connect(self.run_wallpaper)
        for widget in (self.mute, self.favorite, self.btn_set_library):
            row.addWidget(widget)
        box.addWidget(bar)
        self.update_player()

    def apply_item(self, item):
        if item and not item.isHidden():
            self.on_wallpaper_selected(item)
            self.run_wallpaper()

    def toggle_favorite(self):
        key = self.wp_id_input.text().strip()
        if not key:
            return
        self.favorites.symmetric_difference_update([key])
        self.config["favorites"] = sorted(self.favorites)
        self.save_config()
        self.filter_wallpapers()
        self.update_player()

    def sync_library_actions(self):
        visible = self.wp_id_input.text().strip() in self.visible_keys
        self.favorite.setEnabled(visible)
        self.btn_set_library.setEnabled(visible)

    def update_player(self):
        key = self.wp_id_input.text().strip()
        self.sync_library_actions()
        self.favorite.setIcon(
            icon("star", "#ffc760" if key in self.favorites else "#dce2ef")
        )
        self.favorite.setToolTip(
            self._("favorites") + " · " + self.catalog.get(key, {}).get("title", key)
        )
        current = self.active_id
        self.live.setText(self._("playing") if current else self._("local_library_tab"))
        title = self.catalog.get(current, {}).get("title", current) or self._(
            "double_click"
        )
        self.playing.setText(
            self.playing.fontMetrics().elidedText(
                title, Qt.TextElideMode.ElideRight, 365
            )
        )
        self.playing.setToolTip(title)
        pix = self.covers.get(current) if hasattr(self, "covers") else None
        self.thumb.setPixmap((pix or icon("photo")).pixmap(58, 46))
        self.mute.setEnabled(bool(current) and self.backend(current) != "legacy")
        self.mute.setToolTip(
            self._("unmute")
            if self.config.get("last_wallpaper", {}).get("silent")
            else self._("silent_checkbox")
        )
        self.mute.setAccessibleName(self.mute.toolTip())
        self.mute.setIcon(
            icon(
                "muted"
                if self.config.get("last_wallpaper", {}).get("silent")
                else "sound"
            )
        )
        self.list_wallpapers.viewport().update()
