"""Offline GUI regression checks with temporary projects and a fake player."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from PyQt6.QtCore import Qt
from PyQt6.QtTest import QTest
import wallpaper_gui as gui
from picker import Picker, QApplication
from process_manager import stop_process


class PickerFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.cfg = root / "config.json"
        self.cfg.write_text("{}")
        self.keys = []
        for label in ["First wallpaper", "Second wallpaper"]:
            folder = root / label
            folder.mkdir()
            (folder / "project.json").write_text(
                json.dumps({"title": label, "type": "scene"})
            )
            self.keys.append(str(folder))
        self.player = Mock()
        self.player.is_running.return_value = False
        self.player.check.return_value = None
        self.player.start.side_effect = lambda cmd: Mock(poll=lambda: None)
        for change in [
            patch.object(gui, "CONFIG_FILE", self.cfg),
            patch.object(gui, "WallpaperProcessManager", return_value=self.player),
            patch.object(gui.shutil, "which", return_value="stub"),
            patch.object(Picker, "setup_tray", lambda self: None),
            patch.object(Picker, "detect_screens", lambda self: [dict(name="Screen")]),
            patch.object(Picker, "get_steam_workshop_dirs", lambda self: {str(root)}),
        ]:
            change.start()
            self.addCleanup(change.stop)
        self.w = Picker()
        self.addCleanup(self.w.watcher.stop)
        self.addCleanup(self.w.hide)
        self.addCleanup(self.w.wallpaper_watchdog.stop)
        self.addCleanup(self.w.stop_wallpapers)
        self.w.show()
        self.wait()

    def wait(self):
        for _ in range(350):
            QTest.qWait(10)
            if not self.w.jobs and not self.w.pending_playback:
                return
        self.fail("Pending operation timed out")

class CheckPicker(PickerFixture):
    def test_apply(self):
        w = self.w
        grid = w.list_wallpapers
        self.assertEqual(grid.count(), 2)
        pt = grid.visualItemRect(grid.item(0)).center()
        QTest.mouseClick(grid.viewport(), Qt.MouseButton.LeftButton, pos=pt)
        QTest.mouseDClick(grid.viewport(), Qt.MouseButton.LeftButton, pos=pt)
        self.wait()
        self.assertEqual(w.active_id, self.keys[0])
        grid.setCurrentRow(1)
        w.reverse_sorted()
        w.toggle_favorite()
        self.assertEqual(
            json.loads(self.cfg.read_text())["last_wallpaper"]["background_id"],
            self.keys[0],
        )
        self.assertIn(self.keys[1], w.favorites)
        w.gear.click()
        self.assertEqual(w.stack.currentIndex(), 0)
        w.back.click()
        self.assertEqual(w.stack.currentIndex(), 1)
        self.assertNotIn("[build:", w.windowTitle())

    def test_scan(self):
        w = self.w
        w.start_scan()
        self.assertFalse(w.btn_select_folder.isEnabled())
        w.start_scan()
        w.on_sort_change()
        self.wait()
        self.assertTrue(w.btn_scan.isEnabled())
        w.wp_id_input.setText(self.keys[0])
        w.request_generation = w.prop_generation
        w.wp_id_input.setText(self.keys[1])
        w.load_properties_finished((0, '{"old":1}', "", False, self.keys[0]))
        self.assertNotIn("old", w.properties_data)
        w.wp_id_input.clear()
        w.run_wallpaper()
        self.player.start.assert_not_called()

    def test_bad_shutdown(self):
        proc = Mock(args=["example"])
        proc.wait.return_value = -6
        self.assertFalse(stop_process(proc))


if __name__ == "__main__":
    unittest.main()
