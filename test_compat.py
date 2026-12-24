"""Offline regression tests. No Steam install or display required."""
import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

import compat
import legacy
from scene_fixes import day_layers, iris_shader


class Compatibility(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.enterContext(patch.object(legacy, 'ROOT', root / 'runtime'))
        self.workshop = root / 'workshop'
        self.defaults = root / 'projects/defaultprojects'
        self.enterContext(patch.multiple(compat, WORKSHOP=self.workshop,
                                         PROJECTS=root / 'projects'))

    def project(self, key, meta, default=False):
        folder = (self.defaults if default else self.workshop) / key
        folder.mkdir(parents=True)
        (folder / 'project.json').write_text(json.dumps(meta))
        return folder

    def command(self, key):
        return ['linux-wallpaperengine', '--screen-root', 'Virtual-0', '--bg', key]

    def test_passthrough(self):
        for key in ('absent', '42'):
            if key == '42':
                self.project(key, {'type': 'video'})
            cmd = self.command(key)
            self.assertEqual(cmd, compat.desktop_player(cmd))
        window = ['linux-wallpaperengine', '--window', '0x0x640x360', '--bg', '42']
        self.assertEqual(window, compat.desktop_player(window))

    def test_web(self):
        folder = self.project('web', {'type': 'Web', 'general': {
            'supportsaudioprocessing': True,
            'properties': {'a': {'value': False}, 'n': {'value': 0}}}})
        (folder/'index.html').touch()
        cmd = self.command('web') + ['--silent', '--fps', '60', '--volume', '35',
                                     '--set-property', 'a=True', '--set-property', 'n=2']
        player = compat.desktop_player(cmd)
        self.assertEqual(json.loads(player[3]), {'a': {'value': True}, 'n': {'value': 2}})
        self.assertEqual(player[4:], ['60', '35', '--silent'])
        self.assertIn('--monitor-output', compat.desktop_player(cmd, True))
        self.assertNotIn('--monitor-output', compat.desktop_player(cmd+['--no-audio-processing'], True))

    def test_property_order(self):
        folder = self.project('corsair_collection', {'type': 'web', 'general': {
            'properties': {'scene': {'value': 'city'}, 'effect': {'value': 'wave'}}}}, True)
        (folder/'index.html').touch()
        args = compat.desktop_player(self.command(folder.name), True)
        self.assertEqual(list(json.loads(args[3])), ['effect', 'scene'])
        self.assertNotIn('--monitor-output', args)

    def test_pulse_initialization(self):
        folder = self.project('corsair_collection', {'type': 'web', 'general': {
            'properties': {'effect': {'value': 'rainbowpulse'}}}}, True)
        (folder/'index.html').touch()
        cmd = self.command(folder.name)
        self.assertIn('--prime-pulse', compat.desktop_player(cmd))
        self.assertNotIn('--prime-pulse', compat.desktop_player(cmd + ['--disable-mouse']))
        self.assertNotIn('--prime-pulse', compat.desktop_player(cmd + ['--set-property', 'effect=wave']))

    def test_unsupported_model_layers(self):
        folder = self.project('example', {'type': 'scene'}, True)
        scene = {'objects': [{'model': 'models/sky.mdl'}]}
        (folder/'scene.json').write_text(json.dumps(scene))
        self.assertTrue(compat.model_only_project(folder))
        with ExitStack() as stack, self.assertRaisesRegex(ValueError, 'Unsupported'):
            compat.prepare_scene(compat.desktop_player(self.command(folder.name)), stack)
        scene['objects'].append({'image': 'models/ui.json'})
        (folder/'scene.json').write_text(json.dumps(scene))
        self.assertFalse(compat.model_only_project(folder))

    def test_web_environment(self):
        import os
        from process_manager import web_environment
        cmd = ['web-player', 'Virtual-0', '/tmp/838533010/index.html']
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(web_environment(cmd)['QTWEBENGINE_CHROMIUM_FLAGS'],
                             '--disable-gpu-compositing')
            self.assertNotIn('QTWEBENGINE_CHROMIUM_FLAGS', os.environ)
            self.assertIsNone(web_environment(cmd[:2]+['/tmp/other/index.html']))
            self.assertIsNone(web_environment(['native', *cmd[1:]]))
            os.environ['QTWEBENGINE_CHROMIUM_FLAGS'] = '--existing'
            self.assertIsNone(web_environment(cmd))

    def test_block_escape(self):
        folder = self.project('web', {'type': 'web', 'file': '../outside.html'})
        (folder.parent/'outside.html').touch()
        with self.assertRaises(ValueError):
            compat.desktop_player(self.command('web'))

    def test_neon(self):
        folder = self.project('neon_sunset', {'type': 'scene'}, True)
        original = json.dumps({'general': {'orthogonalprojection': None},
                               'objects': [{'image': 'models/cloudsbg.json', 'size': '1147 791'}]})
        (folder/'scene.json').write_text(original)
        cmd = compat.desktop_player(self.command(folder.name))
        with ExitStack() as stack:
            compat.prepare_scene(cmd, stack)
            copy = Path(cmd[-1])/'scene.json'
            self.assertEqual(json.loads(copy.read_text())['general']['orthogonalprojection'],
                             {'width': 1147, 'height': 791})
        self.assertFalse(copy.exists())
        self.assertEqual((folder/'scene.json').read_text(), original)

    def test_day(self):
        data = b'{"visible":{"script":"dateTime.getHours() if (h >= 6 && h <= 7) return true; return false;","value":false}}'
        for hour in range(24):
            patched = day_layers(data, hour)
            self.assertEqual(len(data), len(patched))
            self.assertEqual(json.loads(patched)['visible'], 6 <= hour <= 7)

    def test_timing(self):
        from scene_fixes import gif_timing
        import struct
        data = b'TEXS0001\0' + struct.pack('<I', 11) + bytes(11*32)
        changed = gif_timing(data)
        self.assertEqual(len(changed), len(data))
        for i in range(11):
            self.assertAlmostEqual(struct.unpack_from('<f', changed, 17+i*32)[0], 0.1)
        self.assertEqual(gif_timing(changed), changed)
        self.assertEqual(gif_timing(data[:-1]), data[:-1])

    def test_rotated_atlas_is_private_and_guarded(self):
        import struct
        from scene_fixes import ROTATED, sprite_trailer
        key = "851236090"
        folder = self.project(key, {"type": "scene", "file": "gifscene.json"})
        standard = struct.pack("<If6i", 0, .08, 0, 0, 1200, 0, 0, 843)
        rotated = struct.pack("<If6i", 0, .08, 1200, 1201, 0, -1200, 843, 0)
        table = b"TEXS0001\0" + struct.pack("<I", 16) + standard * 11 + rotated * 5
        package = folder / "gifscene.pkg"
        package.write_bytes(b"payload" + table)
        cmd = self.command(key)
        with ExitStack() as stack:
            compat.prepare_scene(cmd, stack)
            tmp = Path(cmd[-1])
            copy = (tmp / package.name).read_bytes()
            self.assertEqual(len(copy), len(table) + 7)
            self.assertTrue(copy.startswith(b"payloadTEXS0002\0"))
            self.assertEqual(struct.unpack("<I7f", copy[-32:])[4:], (0, -1200, 843, 0))
            self.assertEqual(package.read_bytes(), b"payload" + table)
        self.assertFalse(tmp.exists())
        for bad in (table[:-1], table[:-32] + standard, copy[7:], table[:13] + rotated * 16):
            self.assertIsNone(sprite_trailer(bad, ROTATED[key]))

    def test_cloud_uniform_needs_matching_material(self):
        from scene_fixes import cloud_speed
        v = b'uniform vec2 g_CloudSpeeds; // {"material":"ui_editor_properties_speed","default":"0.01 -0.02"}'
        f = b'uniform vec4 g_CloudSpeeds; // {"material":"ui_editor_properties_speed","default":"0.01 0.01 -0.02 -0.02"}'
        m = b'ui_editor_properties_speed" : "-0.5 0.2 0 0"'
        source = v + f + m
        result = cloud_speed(source)
        self.assertEqual(len(result), len(source))
        self.assertEqual(result.count(b'vec4 g_CloudSpeeds'), 2)
        self.assertEqual(cloud_speed(result), result)
        for other in [v + f, v + m, source + source, source + v]:
            self.assertEqual(cloud_speed(other), other)

    def test_shader(self):
        data = (b'transformedCursorPosition * g_CursorScale * g_CursorScaleMultiplier\r\n'
                b'v_TexCoordIris = da.xy;\r\n#endif\r\n\r\n#endif\r\n\r\n#if MANUALCONTROL')
        patched = iris_shader(data)
        self.assertEqual(len(patched), len(data))
        self.assertEqual(patched.count(b'#endif'), 1)
        self.assertIn(b'transformedCursorPosition.xy', patched)
        self.assertEqual(iris_shader(patched), patched)
        self.assertEqual(iris_shader(data*2), data*2)


if __name__ == '__main__':
    unittest.main()
