"""Offline checks for desktop playback options and helper processes."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import compat
import legacy
import process_manager
import shader_fixes


class PlayerOptions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.workshop = self.root / "workshop"
        self.projects = self.root / "projects"
        self.runtime = self.root / "legacy-runtime"
        for module in (compat, legacy, shader_fixes):
            self.enterContext(patch.multiple(module, HERE=self.root, WORKSHOP=self.workshop,
                                             PROJECTS=self.projects))
        self.enterContext(patch.object(legacy, 'ROOT', self.runtime))

    def project(self, key, data, bundled=False):
        folder = (self.projects / 'defaultprojects' if bundled else self.workshop) / key
        folder.mkdir(parents=True)
        (folder / 'project.json').write_text(json.dumps(data))
        return folder

    def web(self, key, **props):
        folder = self.project(key, {'type': 'web', 'general': {
            'properties': {k: {'value': v} for k, v in props.items()}}})
        (folder / 'index.html').touch()
        return folder

    def command(self, key, *options):
        return ['linux-wallpaperengine', '--screen-root', 'Test', '--bg', key, *options]

    def test_volume_input_and_drag_guard(self):
        self.web('3853880386')
        cmd = self.command('3853880386', '--volume', '0', '--disable-mouse')
        result = compat.desktop_player(cmd)
        for flag in ('--silent', '--protect-background', '--disable-mouse'):
            self.assertIn(flag, result)
        self.web('other')
        self.assertNotIn('--protect-background', compat.desktop_player(self.command('other')))

    def test_idle_visuals_opt_in_and_override(self):
        self.web('1081733658', visual_bar_enabled=False, visualizer_enabled=False)
        cmd = self.command('1081733658')
        self.assertFalse(json.loads(compat.desktop_player(cmd)[3])['visual_bar_enabled']['value'])
        override = cmd + ['--set-property', 'visualizer_enabled=false']
        player = compat.desktop_player(override, idle_visuals=True)
        values = json.loads(player[3])
        self.assertTrue(values['visual_bar_enabled']['value'])
        self.assertFalse(values['visualizer_enabled']['value'])
        self.assertNotIn('--monitor-output', player)

    def test_video_choice_and_preset(self):
        folder = self.web('923576681', backgroundvideo=False, backgroundvideonumber=1)
        (folder/'1.webm').touch()
        cmd = self.command('923576681', '--set-property', 'backgroundvideonumber=2')
        values = json.loads(compat.desktop_player(cmd, idle_visuals=True)[3])
        self.assertTrue(values['backgroundvideo']['value'])
        self.assertEqual(values['backgroundvideonumber']['value'], 2)
        self.project('preset', {'dependency': '923576681', 'preset': {}})
        values = json.loads(compat.desktop_player(self.command('preset'), idle_visuals=True)[3])
        self.assertFalse(values['backgroundvideo']['value'])

    def test_legacy_scope(self):
        bundled = self.project('arsenal', {}, bundled=True)
        other = self.project('arsenal', {})
        self.assertTrue(legacy.eligible(bundled))
        self.assertFalse(legacy.eligible(other))
        self.assertFalse(legacy.available(bundled))
        key = self.project('123', {})
        self.assertFalse(legacy.eligible(key))
        (self.root / 'scene-fallbacks.txt').write_text('123\n')
        self.assertTrue(legacy.eligible(key))
        with patch.object(legacy, 'available', return_value=True):
            player = compat.desktop_player(self.command('123', '--fps', '144', '--disable-mouse'))
        self.assertEqual(player[-2:], ['60', 'pass'])
        self.assertEqual(player[3], str(key/'project.json'))

    def test_unready_runtime_preserves_native_route(self):
        folder = self.project('neon_sunset', {}, bundled=True)
        self.runtime.mkdir()
        self.assertFalse(legacy.available(folder))
        self.assertEqual(compat.desktop_player(self.command('neon_sunset'))[-1], str(folder))

    def test_shader_failure_publishes_nothing(self):
        key = shader_fixes.patches[0][0]
        folder = self.project(key, {})
        (folder/'scene.pkg').touch()
        with patch.object(shader_fixes, 'shader', return_value='unexpected revision'):
            with self.assertRaisesRegex(ValueError, 'Untested'):
                shader_fixes.build()
        self.assertFalse((self.root/'compat-assets').exists())

    def test_stop_result(self):
        proc = Mock(args=['python3', '/private/legacy.py'])
        proc.wait.return_value = -6
        self.assertFalse(process_manager.stop_process(proc))
        proc.wait.assert_called_once_with(timeout=5)
        proc.wait.return_value = 0
        self.assertTrue(process_manager.stop_process(proc))


if __name__ == '__main__':
    unittest.main()
