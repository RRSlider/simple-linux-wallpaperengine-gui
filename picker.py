import signal, sys

pending = "--background" not in sys.argv


def reveal(*args):
    global pending
    pending = True


signal.signal(signal.SIGUSR1, reveal)
from wallpaper_gui import QApplication, WallpaperApp, QTimer


class Picker(WallpaperApp):
    def restore_last_wallpaper(self):
        saved = self.config.get("last_wallpaper")
        if saved:
            names = [s["name"] for s in self.screens if s.get("name")]
            if names and saved.get("screen") not in names:
                primary = QApplication.primaryScreen()
                saved["screen"] = (
                    primary.name() if primary and primary.name() in names else names[0]
                )
        super().restore_last_wallpaper()

    def detect_screens(self):
        return [
            dict(
                name=s.name(),
                x=s.geometry().x(),
                y=s.geometry().y(),
                w=s.geometry().width(),
                h=s.geometry().height(),
            )
            for s in QApplication.screens()
            if s.name()
        ] or super().detect_screens()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    window = Picker()

    def check():
        global pending
        if pending:
            pending = False
            window.show_manager()

    timer = QTimer()
    timer.timeout.connect(check)
    timer.start(250)
    sys.exit(app.exec())
