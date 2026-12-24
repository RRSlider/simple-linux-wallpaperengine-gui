"""Temporary libraries exercise the UI without accessing the user's desktop."""
import json
from pathlib import Path
import tempfile
import time
from unittest.mock import Mock, patch

from test_picker import PickerFixture, Qt, QTest, gui
import compat


class CheckInteraction(PickerFixture):
    def select(self, i=0):
        self.w.wp_id_input.setText(self.keys[i])

    def commit(self):
        self.assertIsNotNone(self.w.pending_playback)
        self.w.commit_playback(self.w.pending_playback[2])

    def saved(self):
        return json.loads(self.cfg.read_text())

    def web(self):
        root = Path(self.keys[0])
        (root / "index.html").write_text("<html></html>")
        (root / "project.json").write_text(json.dumps({
            "type": "web", "general": {"supportsaudioprocessing": True, "properties": {
                "speed": {"type": "slider", "value": 5},
                "visible": {"type": "bool", "value": True},
                "note": {"type": "text", "value": "Title"}}}}))
        self.select()

    def test_search_sort_and_favorites(self):
        w = self.w
        w.list_wallpapers.setCurrentRow(1)
        w.search_input.setText("  sEcOnD  ")
        w.toggle_favorite()
        w.only_favorites.setChecked(True)
        w.sorting_type.setCurrentIndex(1)
        w.reverse_sorted()
        w.start_scan()
        self.wait()
        self.assertEqual(w.wp_id_input.text(), self.keys[1])
        self.assertEqual(w.search_input.text(), "  sEcOnD  ")
        self.assertEqual(w.count_label.text(), "1 / 2")
        w.search_input.setText(self.keys[0])
        self.assertEqual(w.count_label.text(), "0 / 2")
        w.btn_set_library.click()
        self.player.start.assert_not_called()
        self.assertEqual(self.saved()["favorites"], [self.keys[1]])

    def test_keyboard_navigation(self):
        w = self.w
        w.activateWindow()
        QTest.qWait(40)
        QTest.keyClick(w, Qt.Key.Key_Comma, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(w.stack.currentIndex(), 0)
        QTest.keyClick(w, Qt.Key.Key_F, Qt.KeyboardModifier.ControlModifier)
        self.assertTrue(w.search_input.hasFocus())
        w.gear.click()
        QTest.keyClick(w, Qt.Key.Key_Escape)
        self.assertEqual(w.stack.currentIndex(), 1)
        grid = w.list_wallpapers
        grid.setCurrentRow(0)
        grid.setFocus()
        QTest.keyClick(grid, Qt.Key.Key_Return)
        self.commit()
        self.assertEqual(w.active_id, self.keys[0])
        self.player.start.assert_called_once()

    def test_all_languages_keep_sort_and_search(self):
        w = self.w
        w.sorting_type.setCurrentIndex(1)
        w.search_input.setText("First")
        self.assertEqual(w.combo_lang.count(), 6)
        for n in [1, 2, 3, 4, 5, 0]:
            w.combo_lang.setCurrentIndex(n)
            self.assertEqual(w.i18n.current_code, w.combo_lang.currentData())
            self.assertEqual(w.heading.text(), w._("local_library_tab"))
            self.assertEqual(w.sorting_type.currentIndex(), 1)
            self.assertEqual(w.search_input.text(), "First")
            self.assertEqual(self.saved()["sorting_type"], "Subscription Date")
            self.assertNotEqual(w.idle_visuals.text(), "idle_visuals")
            self.assertEqual(w.windowTitle(), w._("app_title"))

    def test_quick_mute_uses_playing_project(self):
        w = self.w
        self.select()
        w.slider_volume.setValue(41)
        w.run_wallpaper()
        self.commit()
        self.select(1)
        w.mute.click()
        self.commit()
        self.assertIn("--silent", w.active_cmd)
        w.mute.click()
        self.commit()
        self.assertNotIn("--silent", w.active_cmd)
        self.assertEqual(w.active_cmd[w.active_cmd.index("--volume") + 1], "41")
        self.assertEqual(w.active_id, self.keys[0])
        self.assertEqual(w.wp_id_input.text(), self.keys[1])

    def test_web_edits_save_only_override_and_reset_after_reload(self):
        w = self.w
        self.web()
        with patch.object(gui.subprocess, "Popen", side_effect=AssertionError):
            w.load_properties()
        self.assertEqual(set(w.properties_data), {"speed", "visible"})
        self.assertEqual(w.explicit_properties(), {})
        w.properties_combo.setCurrentText("speed")
        w.properties_value.setText("7")
        w.apply_property_value()
        self.commit()
        self.assertEqual(set(w.explicit_properties()), {"speed"})
        self.assertIn("speed=7", w.active_cmd)
        self.select(1)
        self.select()
        w.load_properties()
        w.properties_combo.setCurrentText("speed")
        self.assertEqual(w.properties_value.text(), "7")
        w.properties_value.setText("5")
        w.btn_apply_prop.click()
        self.commit()
        self.assertEqual(self.saved()["properties_by_wallpaper"][self.keys[0]], {})

    def test_web_options_are_independent(self):
        w = self.w
        self.web()
        self.assertFalse(w.web_audio.isChecked())
        self.assertTrue(w.web_audio.isEnabled())
        self.assertFalse(w.idle_visuals.isEnabled())
        w.chk_silent.setChecked(True)
        w.web_audio.click()
        self.commit()
        self.assertTrue(self.player.web_audio)
        w.chk_no_proc.click()
        self.commit()
        self.assertFalse(w.web_audio.isEnabled())
        self.assertNotIn("--monitor-output", compat.desktop_player(w.active_cmd, True))
        self.select(1)
        self.assertFalse(w.web_audio.isEnabled())
        self.assertTrue(w.chk_fs_pause.isEnabled())

    def test_legacy_cap_and_recovery(self):
        w = self.w
        w.slider_fps.setValue(95)
        with patch.object(w, "backend", return_value="legacy"):
            self.select()
            for control in (w.chk_silent, w.slider_volume, w.btn_load_props,
                            w.btn_apply_prop, w.combo_scaling, w.chk_parallax):
                self.assertFalse(control.isEnabled())
            self.assertEqual(w.slider_fps.value(), 60)
        self.select(1)
        self.assertEqual(w.slider_fps.value(), 95)
        self.assertTrue(w.slider_volume.isEnabled())

    def test_repeated_apply_cancel_and_stale_commit(self):
        w = self.w
        self.select()
        w.run_wallpaper()
        old = w.pending_playback[2]
        w.run_wallpaper()
        self.player.start.assert_called_once()
        self.select(1)
        w.run_wallpaper()
        w.commit_playback(old)
        self.assertFalse(w.active_id)
        self.assertNotIn("last_wallpaper", self.saved())
        w.stop_wallpapers()
        self.wait()
        self.assertFalse(w.active_id)

    def test_bad_launch_and_early_exit_keep_last_good(self):
        w = self.w
        self.select()
        w.run_wallpaper()
        self.commit()
        good = self.saved()
        self.select(1)
        self.player.start.side_effect = OSError("cannot start")
        w.run_wallpaper()
        self.assertEqual(self.saved(), good)
        self.player.start.side_effect = lambda cmd: Mock(poll=lambda: 9)
        w.run_wallpaper()
        self.commit()
        self.player.check.return_value = dict(expected=False, returncode=9, log_path=None)
        w.check_wallpaper_process()
        self.assertIsNone(w.pending_playback)
        self.assertFalse(w.active_id)
        self.assertIn("9", w.status_bar.currentMessage())
        self.assertEqual(self.saved(), good)

    def test_invalid_inputs_leave_running_player_alone(self):
        w = self.w
        self.select()
        w.run_wallpaper()
        self.commit()
        self.player.is_running.return_value = True
        self.select(1)
        w.input_custom_args.setText('--layer "bottom')
        w.run_wallpaper()
        w.input_custom_args.clear()
        w.screen_combo.setEditText("Missing")
        w.run_wallpaper()
        w.screen_combo.setEditText("Screen")
        w.wp_id_input.setText(str(self.cfg.parent / "missing"))
        w.run_wallpaper()
        (Path(self.keys[1]) / "project.json").write_text(
            '{"dependency":"missing-project","preset":{}}')
        self.select(1)
        w.run_wallpaper()
        self.player.start.assert_called_once()
        self.player.stop.assert_not_called()
        self.assertEqual(w.active_id, self.keys[0])

    def test_custom_arguments_and_controls(self):
        w = self.w
        self.select()
        w.input_custom_args.setText('--assets-dir "/tmp/folder with spaces"')
        w.slider_volume.setValue(0)
        w.slider_fps.setValue(65)
        w.chk_mouse.setChecked(True)
        w.chk_parallax.setChecked(True)
        w.combo_scaling.setCurrentText("fit")
        self.commit()
        cmd = w.active_cmd
        for flag, value in [("--volume", "0"), ("--fps", "65"),
                            ("--assets-dir", "/tmp/folder with spaces"), ("--scaling", "fit")]:
            self.assertEqual(cmd[cmd.index(flag) + 1], value)
        self.assertTrue({"--disable-mouse", "--disable-parallax"}.issubset(cmd))

    def test_timeout_retains_edits(self):
        w = self.w
        self.select()
        w.populate_properties_combo({"rate": {"value": "3"}})
        with patch.object(w, "list_properties_logic", return_value=(
                0, '{"rate":9}', "", True, self.keys[0])):
            w.btn_load_props.click()
            self.wait()
        self.assertEqual(w.properties_data["rate"]["value"], "3")
        self.assertTrue(w.btn_load_props.isEnabled())
        self.assertEqual(w.status_bar.currentMessage(), w._("status_properties_none_timeout"))

    def test_manual_directory_once_and_broken_metadata(self):
        w = self.w
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "external"
            path.mkdir()
            (path / "project.json").write_text('{"title":"Third","type":"scene"}')
            bad = Path(d) / "bad"
            bad.mkdir()
            (bad / "project.json").write_text('{')
            with patch.object(gui.QFileDialog, "getExistingDirectory", side_effect=[d, d, str(path), ""]):
                for _ in range(4):
                    w.manual_scan()
                    self.wait()
            self.assertEqual(len(w.catalog), 3)
            self.assertEqual(len(w.manual_dirs), 2)
            w.wp_id_input.setText(str(path))
            w.run_wallpaper()
            self.commit()
            self.assertEqual(w.active_id, str(path))

    def test_watcher_detects_new_and_removed_project(self):
        w = self.w
        w.watcher.timer.setInterval(100)
        new = self.cfg.parent / "incoming"
        new.mkdir()
        project = new / "project.json"
        project.write_text('{"title":"New","type":"scene"}')
        for n in (3, 2):
            for _ in range(100):
                QTest.qWait(20)
                if len(w.catalog) == n and not w.jobs:
                    break
            self.assertEqual(len(w.catalog), n)
            if n == 3:
                project.unlink()

    def test_quit_during_scan_and_property_job(self):
        w = self.w
        self.select()
        def slow(key):
            time.sleep(.08)
            return 0, "{}", "", False, key
        with patch.object(w, "list_properties_logic", side_effect=slow), patch.object(gui.QApplication, "quit") as quit_app:
            w.load_properties()
            w.start_scan()
            self.assertEqual(len(w.jobs), 2)
            w.quit_app()
            self.wait()
            quit_app.assert_called_once()
            self.assertFalse(w.watcher.observer.is_alive())

    def test_malformed_profile_recovers_without_writing(self):
        w = self.w
        for data in ("[", "null", "[]", '{"last_wallpaper":"oops","properties_by_wallpaper":42}'):
            self.cfg.write_text(data)
            w.load_config_data()
            self.assertNotIn("last_wallpaper", w.config)
            self.assertEqual(w.config["properties_by_wallpaper"], {})
            self.assertEqual(self.cfg.read_text(), data)
        self.cfg.write_text(json.dumps({
            "favorites": [self.keys[0], None, {}], "current_language": [],
            "library_dirs": 4, "last_wallpaper": {
                "background_id": self.keys[0], "fps": "fast", "volume": 65,
                "web_audio": "false", "silent": True, "screen": ["missing"]},
            "properties_by_wallpaper": {self.keys[0]: {"ok": {"value": 0}, "bad": 7}}
        }))
        w.load_config_data()
        w.restore_last_wallpaper()
        self.commit()
        self.assertEqual(w.config["favorites"], [self.keys[0]])
        self.assertEqual(w.slider_fps.value(), 30)
        self.assertFalse(w.web_audio.isChecked())
        self.assertEqual(w.slider_volume.value(), 65)
        self.assertIn("--silent", w.active_cmd)
        self.assertEqual(w.properties_data["ok"]["value"], "0")

    def test_stop_then_restore_last_success(self):
        w = self.w
        self.select()
        w.slider_volume.setValue(58)
        w.chk_silent.setChecked(True)
        w.run_wallpaper()
        self.commit()
        w.stop_wallpapers()
        self.assertFalse(w.mute.isEnabled())
        self.select(1)
        w.chk_silent.setChecked(False)
        w.load_config_data()
        w.restore_last_wallpaper()
        self.commit()
        self.assertTrue(w.chk_silent.isChecked())
        self.assertEqual(w.active_id, self.keys[0])
        self.assertEqual(w.slider_volume.value(), 58)

    def test_keypad_enter_only_with_visible_selection(self):
        grid = self.w.list_wallpapers
        grid.setCurrentRow(1)
        self.w.search_input.setText("First")
        QTest.keyClick(grid, Qt.Key.Key_Enter, Qt.KeyboardModifier.KeypadModifier)
        self.player.start.assert_not_called()
        self.w.search_input.clear()
        QTest.keyClick(grid, Qt.Key.Key_Enter, Qt.KeyboardModifier.KeypadModifier)
        self.commit()
        self.assertEqual(self.w.active_id, self.keys[1])

    def test_idle_toggle_only_for_supported_web_projects(self):
        w = self.w
        root = self.cfg.parent
        folder = root / "1081733658"
        folder.mkdir()
        (folder / "index.html").touch()
        (folder / "project.json").write_text(json.dumps({
            "type": "web", "general": {"properties": {"visualizer_enabled": {"value": False}}}}))
        with patch.object(compat, "WORKSHOP", root):
            w.wp_id_input.setText(folder.name)
            self.assertTrue(w.idle_visuals.isEnabled())
            self.assertFalse(w.idle_visuals.isChecked())
            w.idle_visuals.click()
            self.commit()
            self.assertTrue(self.player.idle_visuals)
            self.assertFalse(self.player.web_audio)
            self.assertTrue(self.saved()["last_wallpaper"]["idle_visuals"])
            w.load_properties()
            self.assertEqual(w.properties_data["visualizer_enabled"]["value"], "True")
            self.assertEqual(w.explicit_properties(), {})

    def test_scale_defaults_to_fill_and_preserves_explicit_choice(self):
        w = self.w
        self.select()
        self.assertEqual(w.combo_scaling.currentText(), "fill")
        w.run_wallpaper()
        self.commit()
        self.assertEqual(w.active_cmd[w.active_cmd.index("--scaling") + 1], "fill")
        w.combo_scaling.setCurrentText("default")
        self.commit()
        self.assertTrue(self.saved()["renderer_default"])
        self.assertNotIn("--scaling", w.active_cmd)
        w.combo_scaling.setCurrentText("stretch")
        self.commit()
        self.assertFalse(self.saved()["renderer_default"])
        self.assertEqual(self.saved()["scale"], "stretch")

    def test_scale_migration_and_restart(self):
        for saved, expected in [
            ({"scale": "default"}, "fill"),
            ({"scale": "default", "renderer_default": True}, "default"),
            ({"scale": "fit"}, "fit"),
            ({"scale": "stretch"}, "stretch")
        ]:
            self.cfg.write_text(json.dumps(saved))
            with patch.object(type(self.w), "start_scan", return_value=None):
                new = type(self.w)()
                try:
                    self.assertEqual(new.combo_scaling.currentText(), expected)
                    self.assertEqual(self.saved(), saved)
                finally:
                    new.wallpaper_watchdog.stop()
                    new.watcher.stop()
                    new.hide()
                    new.deleteLater()
