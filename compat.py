"""Launch adapter for Simple Linux Wallpaper Engine GUI (Wayland)."""
from pathlib import Path
import json
import sys
import shutil
import tempfile
from scene_fixes import FIXES, ROTATED, sprite_trailer

HERE = Path(__file__).resolve().parent
STEAM = Path.home()/'.local/share/Steam/steamapps'
WORKSHOP = STEAM/'workshop/content/431960'
PROJECTS = STEAM/'common/wallpaper_engine/projects'

def read(folder):
    return json.loads((folder/'project.json').read_text(encoding='utf-8-sig'))

def resolve(key):
    if Path(key).is_absolute():
        local = Path(key).resolve()
        return local if (local / 'project.json').is_file() else None
    for root in (WORKSHOP, PROJECTS/'myprojects', PROJECTS/'defaultprojects'):
        folder = (root/key).resolve()
        if folder.parent == root.resolve() and (folder/'project.json').is_file():
            return folder
    return None

MODEL_NOTICE = "Unsupported 3D scene. This renderer cannot draw the project's model layers."


def requires_models(scene):
    objects = scene.get('objects', [])
    return (not scene.get('general', {}).get('orthogonalprojection')
            and any(o.get('model') for o in objects)
            and not any(o.get('image') for o in objects))


def model_only_project(folder):
    folder = Path(folder).resolve()
    if folder.parent != (PROJECTS/'defaultprojects').resolve():
        return False
    try:
        project = read(folder)
        if project.get('type', 'scene').lower() != 'scene':
            return False
        scene = (folder/project.get('file', 'scene.json')).resolve()
        return scene.parent == folder and requires_models(json.loads(scene.read_text(encoding='utf-8-sig')))
    except (ValueError, OSError, AttributeError, TypeError):
        return False


def prepare_scene(cmd, resources):
    """Keep compatibility changes private for the lifetime of the player."""
    if '--bg' not in cmd or '--screen-root' not in cmd:
        return
    i = cmd.index('--bg') + 1
    if cmd[i] in ROTATED:
        original = resolve(cmd[i])
        if not original:
            return
        package = original / 'gifscene.pkg'
        layout = ROTATED[cmd[i]]
        size = 13 + 32 * layout[0]
        if not package.is_file() or not size <= package.stat().st_size <= 96 * 1024 * 1024:
            return
        with package.open('rb') as source:
            source.seek(-size, 2)
            trailer = sprite_trailer(source.read(size), layout)
        if trailer is not None:
            tmp = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix='we-scene-')))
            shutil.copyfile(original / 'project.json', tmp / 'project.json')
            dest = tmp / package.name
            shutil.copyfile(package, dest)
            with dest.open('r+b') as output:
                output.seek(-size, 2)
                output.write(trailer)
            cmd[i] = str(tmp)
        return
    if cmd[i] in FIXES:
        original = resolve(cmd[i])
        if not original:
            return
        name = 'gifscene.pkg' if cmd[i] == '843503333' else 'scene.pkg'
        package = original/name
        limit = 68 if name == 'gifscene.pkg' else 64
        if package.is_file() and package.stat().st_size < limit*1024*1024:
            data = package.read_bytes()
            patched = FIXES[cmd[i]](data)
            if patched != data and len(patched) == len(data):
                tmp = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix='we-scene-')))
                shutil.copyfile(original/'project.json', tmp/'project.json')
                (tmp/name).write_bytes(patched)
                cmd[i] = str(tmp)
        return
    folder = Path(cmd[i])
    if folder.parent != (PROJECTS/'defaultprojects').resolve():
        return
    project = read(folder)
    if project.get('type', 'scene').lower() != 'scene':
        return
    file = (folder / project.get('file', 'scene.json')).resolve()
    if file.parent != folder or not file.is_file():
        return
    scene = json.loads(file.read_text(encoding='utf-8-sig'))
    general = scene.get('general', {})
    if general.get('orthogonalprojection'):
        return
    objects = scene.get('objects', [])
    if requires_models(scene):
        raise ValueError(MODEL_NOTICE)
    if folder.name != 'neon_sunset':
        return
    size = next((o.get('size') for o in objects if o.get('image') == 'models/cloudsbg.json'), None)
    if not isinstance(size, str):
        return
    width, height = map(lambda n: int(float(n)), size.split())
    if width <= 0 or height <= 0:
        raise ValueError('Invalid scene dimensions')
    general['orthogonalprojection'] = dict(width=width, height=height)
    tmp = Path(resources.enter_context(tempfile.TemporaryDirectory(prefix='we-scene-')))
    copy = tmp / folder.name
    if any(f.is_symlink() for f in folder.rglob('*')):
        raise ValueError('Unexpected symlink in bundled scene')
    shutil.copytree(folder, copy)
    (copy/file.name).write_text(json.dumps(scene), encoding='utf8')
    cmd[i] = str(copy)


# Original selection matters for presets that share a base project.
PROTECT_BACKGROUND = frozenset({
    '3853880386', '2905017768', '1289961420', '1104570570',
    '860918312', '873704888', '822216824', '1574846002',
})


def desktop_player(command, web_audio=False, idle_visuals=False):
    cmd = list(command)
    if '--bg' not in cmd or '--screen-root' not in cmd:
        return cmd
    i = cmd.index('--bg')+1
    folder = resolve(cmd[i])
    if not folder:
        return cmd
    selected = folder.name
    project = read(folder)
    preset = {}
    if 'dependency' in project and 'preset' in project:
        dependency = str(project['dependency'])
        base = resolve(dependency) if Path(dependency).name == dependency else None
        if not base:
            raise ValueError('Preset requires a missing base wallpaper')
        preset = dict(project['preset'])
        for k, v in preset.items():
            if isinstance(v,str) and v.startswith('files/'):
                f = (folder/v).resolve()
                if f.is_relative_to(folder) and f.is_file():
                    preset[k] = str(f)
        folder, project = base, read(base)
    key = folder.name
    kind = project.get('type','scene').lower()
    cmd[i] = key if folder.parent == WORKSHOP.resolve() else str(folder)
    if kind == 'scene' and not preset:
        from legacy import available
        if available(folder):
            fps = cmd[cmd.index('--fps')+1] if '--fps' in cmd else '30'
            return [sys.executable, str(HERE / 'legacy.py'), cmd[cmd.index('--screen-root')+1],
                    str(folder / 'project.json'), str(max(1, min(60, int(fps)))),
                    'pass' if '--disable-mouse' in cmd else 'mouse']
    if kind == 'web':
        html = (folder/project.get('file','index.html')).resolve()
        if not html.is_relative_to(folder) or not html.is_file():
            raise ValueError('Invalid local HTML file')
        props = project.get('general',{}).get('properties',{})
        values = {k: {'value': v.get('value')} for k,v in props.items() if isinstance(v,dict) and 'value' in v}
        # These two web projects ship with their standalone visuals off.
        # Apply optional idle defaults before explicit settings, never to presets.
        if idle_visuals and selected == key and not preset:
            defaults = {}
            if key == '1081733658':
                defaults = dict(visualizer_idletimeout=1, visual_bar_hideinactive=False,
                                visualizer_enabled=True, visual_bar_enabled=True,
                                visualizer_idleanimation=True, visualizer_idlestate=True)
            elif key == '923576681' and (folder / '1.webm').is_file():
                defaults = dict(backgroundvideo=True, backgroundcoloropacity=45)
                values.pop('backgroundvideonumber', None)
            values.update({k: {'value': v} for k, v in defaults.items() if k in props})
        for k,v in preset.items():
            values[k] = {'value':v}
        for n,arg in enumerate(cmd[:-1]):
            if arg == '--set-property':
                k,_,v = cmd[n+1].partition('=')
                if k not in values and k in props and isinstance(props[k], dict) and 'value' in props[k]:
                    values[k] = {'value': props[k]['value']}
                if k in values:
                    default = values[k]['value']
                    if isinstance(default,bool):
                        v = v.lower() in ('1','yes','true','on')
                    elif isinstance(default,(float,int)):
                        v = float(v)
                    values[k] = {'value':v}
        # CORSAIR's scene handler resets the current effect on first load.
        if key == 'corsair_collection' and 'effect' in values:
            values = {'effect': values['effect'], **values}
        if '--disable-parallax' in cmd:
            values['parallax'] = {'value':0}
        def option(name, default):
            return int(cmd[cmd.index(name)+1]) if name in cmd else default
        fps = max(1, min(240, option('--fps', 30)))
        volume = max(0, min(100, option('--volume', 15)))
        player = [str(HERE/'web-player'), cmd[cmd.index('--screen-root')+1],
                  str(html), json.dumps(values, ensure_ascii=False), str(fps), str(volume)]
        # CORSAIR pulse drawing waits for a first pointer position.
        if (key == 'corsair_collection' and '--disable-mouse' not in cmd
                and values.get('effect', {}).get('value') in ('rainbowpulse', 'pulse')):
            player.append('--prime-pulse')
        if '--disable-mouse' in cmd:
            player.append('--disable-mouse')
        if selected in PROTECT_BACKGROUND:
            player.append('--protect-background')
        if '--silent' in cmd or volume == 0:
            player.append('--silent')
        if (web_audio and project.get('general', {}).get('supportsaudioprocessing')
                and '--no-audio-processing' not in cmd):
            player.append('--monitor-output')
        return player
    if preset:
        for k,v in preset.items():
            if v is not None and k in project.get('general',{}).get('properties',{}):
                cmd.extend(['--set-property', k+'='+(json.dumps(v) if isinstance(v,bool) else str(v))])
    fixes = HERE / "compat-assets"
    if (kind == "scene" and folder.parent == WORKSHOP.resolve() and (fixes/"enabled.txt").is_file()
            and key in (fixes/"enabled.txt").read_text().splitlines()):
        if "--assets-dir" in cmd:
            cmd[cmd.index("--assets-dir")+1] = str(fixes)
        else:
            cmd.extend(["--assets-dir", str(fixes)])
        return cmd
    if kind=='scene' and folder.parent == WORKSHOP.resolve() and (HERE/'assets').is_dir() and (HERE/'fixed.txt').is_file() and key in (HERE/'fixed.txt').read_text().splitlines():
        if '--assets-dir' in cmd:
            cmd[cmd.index('--assets-dir')+1] = str(HERE/'assets')
        else:
            cmd.extend(['--assets-dir',str(HERE/'assets')])
    return cmd
