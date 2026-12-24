# Compatibility and testing

This build targets KDE Plasma on Wayland. It relies on a separately installed [linux-wallpaperengine](https://github.com/Almamu/linux-wallpaperengine) and the user’s own Wallpaper Engine content. The GUI searches local projects. It does not download Workshop items.

## Players

| Project | Playback path | Known limits |
| --- | --- | --- |
| Scenes and videos | Native Linux renderer | Unsupported effects such as volumetric lights can be missing. Video decoding depends on the installed codecs and drivers. |
| Web projects and local presets | Qt WebEngine Quick on a desktop layer | Pages can ignore FPS hints. Media session integration, remote resources and automatic fullscreen pause are limited. |
| Selected legacy 3D scenes | Optional Proton bridge | Extra memory and startup time. One session at a time, up to 60 FPS. The bridge forwards pointer input when enabled. Property editing, volume, audio response and fullscreen pause are unavailable. |

The picker saves a selection after the player stays running through a short startup check. A running process can still need more time to draw its first frame. Stop and try a different project if an effect is unavailable. **Show Log File** opens the local player log. Logs can include file paths, launch options and project IDs. Review them before sharing.

## Audio and privacy

**React to system audio in web wallpapers** is off by default. Enabling it sends 64 frequency levels per channel from the default output monitor to supporting local wallpaper scripts. This requires `parec` from `pulseaudio-utils`. It does not select a microphone. **Disable audio reactivity** takes priority. Muting the wallpaper’s media is independent of sharing output levels. **Show idle visuals** provides an alternative for two supported standalone visualizers. Explicit property values and presets take priority.

## Private scene fixes

The launcher applies selected corrections for animation frame tables, shaders and time-of-day layers in temporary project copies. Original Steam files stay in place.

From the application directory, the following commands prepare independent, optional asset trees. Run them separately with the app stopped. Use a writable installation directory and allow approximately 415 MiB for each tree.

```sh
python3 enable_effects.py
python3 shader_fixes.py
```

- The particle overlay matches installed scene packages locally by size and SHA-256 against `effect-revisions.txt`. It writes a local selection to `fixed.txt`. Updated or unknown packages are skipped. Extra effects can reduce frame rate. Remove one project ID from the local selection or move the file aside to disable the entire overlay.
- The second builder checks expected shader revisions and prepares `compat-assets` for selected scenes. Move that directory aside to disable the changes.
- To rebuild after a Steam update, move the previous generated directories and selection file aside first. Keep local assets, project files and logs private.

## Proton bridge

This optional feature runs an existing, licensed copy of the player on Linux. It requires native Steam, Wallpaper Engine with a working app 431960 prefix, Proton Experimental, KWin Wayland, Xwayland, `dbus-run-session`, GNU cp and the X11, Xext and Xtst libraries. Allow about 1.6 GiB plus caches. Use trusted projects only. A private display and a copied prefix do not provide a security sandbox.

When building from source, install X11, Xext and Xtst development headers and run `make bridge`. Then, from the final installation directory, run the following command once.

```sh
python3 legacy.py --prepare
```

The helper creates a local runtime with copied assets, application files and a separate compatibility prefix. It supports eight bundled scenes and the entries in `scene-fallbacks.txt`. Move the selection file aside to keep Workshop scenes native. Exit the app and move `legacy-runtime` aside to disable the bridge or prepare a fresh copy after an update. Never distribute the runtime or prefix.

## Troubleshooting

- **The app cannot find the player.** Check `command -v linux-wallpaperengine` in the terminal used to launch the GUI. Check that Plasma reports a Wayland session.
- **The wallpaper has repeated edges.** Set scaling to Fill. To preserve the whole image with margins, try Fit and border clamping. An older implicit default becomes Fill on first use. You can reselect default for the renderer’s own scaling.
- **A web project is still.** Check the project’s audio, pointer and idle settings. Verify that the QML WebEngine module is installed. A preset needs its base wallpaper. Some projects log media errors when a disabled background video has no source.
- **The wrong wallpaper appears during Peek at Desktop.** Exit other wallpaper managers. The web player and bridge request the desktop role. Native behavior depends on the renderer and compositor.

## Developer checks

Run `python3 -m unittest discover -v` in the app environment. The UI tests simulate player processes and use temporary project folders. They do not verify rendering.

The optional checks below execute installed wallpaper projects. Only use trusted projects. For a separate virtual compositor, launch an isolated session in one terminal.

```sh
dbus-run-session -- kwin_wayland --virtual --width 640 --height 360 --no-lockscreen --socket we-audit
```

In another terminal with the same runtime directory, from the application folder, run the following command.

```sh
env -u DISPLAY WAYLAND_DISPLAY=we-audit python3 check_library.py --idle-visuals
```

The checker stores local previews and logs under `checks/`. Use `python3 watch.py` on the normal desktop to review results. Stop the virtual compositor afterward. The separate `check_playback.py` tool accepts project IDs in a dedicated single-output headless Sway session with grim and swaymsg. Frame sampling cannot establish a pixel match to the original player.

Two optional source patches target linux-wallpaperengine revision `a0ddce586e9ff12e9d31ca6b103f6036cc1b68fe`. The desktop patch changes the native layer namespace. The readback patch separates an existing OpenGL error from an actual screenshot failure. Neither patch is applied by the GUI. Review each patch and use `git apply --check` in a separate renderer checkout before building.
