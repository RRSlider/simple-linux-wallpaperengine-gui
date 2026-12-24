# Simple Linux Wallpaper Engine GUI

A Linux desktop app for browsing, customizing and playing your installed Wallpaper Engine projects. This fork of [Maxnights’ GUI](https://github.com/Maxnights/simple-linux-wallpaperengine-gui) uses [Almamu’s linux-wallpaperengine](https://github.com/Almamu/linux-wallpaperengine) for native playback and focuses on KDE Plasma on Wayland.

[Download the Linux release](https://github.com/RRSlider/simple-linux-wallpaperengine-gui/releases/latest) · [Changes](CHANGELOG.md) · [Compatibility and troubleshooting](docs/compatibility.md)

![Local Library with wallpaper previews, favorite stars, search, sorting and a Now playing bar](docs/library.png)

## Get started

Use a Wayland session, Python 3.11 or newer, and your own native Steam installation of Wallpaper Engine. This fork currently expects its main Steam library under `~/.local/share/Steam/steamapps`. Install [linux-wallpaperengine](https://github.com/Almamu/linux-wallpaperengine) separately and make sure its executable is on your PATH. Exit any other wallpaper manager before starting playback.

### Linux x86-64 release

Download and extract the Linux archive into a writable folder. Open a terminal in that folder. The archive contains the Python app and two native Linux helpers. You still need the Python modules and compatible system libraries. The packaged helpers were built on Ubuntu 26.10 with Qt 6.11 and LayerShellQt 6. Use a source build if your distribution ships different library versions.

On compatible Ubuntu systems, install the Python and runtime packages from your distribution.

```sh
sudo apt install python3-pyqt6 python3-pyqt6.qtsvg python3-watchdog python3-packaging python3-pil \
    qt6-wayland qml6-module-qtquick qml6-module-qtwebengine liblayershellqtinterface6 \
    libfftw3-single3 libx11-6 libxext6 libxtst6
./run_gui.sh
```

If your backend lives in a local build directory, first run `export PATH="$HOME/linux-wallpaperengine/build/output:$PATH"` with the path adjusted for your installation. The optional Proton bridge requires [additional setup](docs/compatibility.md#proton-bridge).

### Build from source

Use a C++20 compiler, Make, pkg-config, Python with venv, and the development files for Qt Quick, Qt WebEngine Quick, FFTW3 and LayerShellQt. On Ubuntu, these include `qt6-declarative-dev`, `qt6-webengine-dev`, `libfftw3-dev` and `liblayershellqtinterface-dev`. Install the QML modules and Wayland plugin listed above as well.

```sh
git clone https://github.com/RRSlider/simple-linux-wallpaperengine-gui.git
cd simple-linux-wallpaperengine-gui
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
make
./run_gui.sh
```

The launcher uses the local virtual environment when present. Run the app as your regular desktop user. To test with separate settings and logs, launch with `XDG_CONFIG_HOME="$PWD/test-config" XDG_STATE_HOME="$PWD/test-state" ./run_gui.sh`.

## Choose a wallpaper

- Search by title or ID with **Ctrl+F**. Use the folder button to add a project or library. Refresh rescans the available folders.
- Click a card to select it. Double-click, press **Enter** on the card, or choose **Set Wallpaper** to play it.
- The star toggles the selected project’s favorite status. The playback bar identifies the active wallpaper. Its mute control targets the playing project while you browse.
- Open settings with the gear or **Ctrl+,**. Use **Escape** to return to the library.
- Closing the window hides it in the tray. **Stop** ends playback. Choose **Exit** in the tray to quit the app. The next launch restores the last saved selection.

![Settings with monitor selection, audio controls, FPS, scaling and project properties](docs/settings.png)

## Playback options

**Fill** preserves proportions and crops the edges when the source and screen have different shapes. This prevents repeated strips on many 16:10 displays. To keep the full image, try **Fit** with **border** clamping.

For web wallpapers, use **Load** to read properties from local project metadata. Select a property, enter a value and choose **Apply**. Web projects may ignore FPS or other settings. System audio analysis is optional and disabled initially. See [audio and privacy](docs/compatibility.md#audio-and-privacy) before turning it on.

Only open projects you trust. Some scenes rely on effects, codecs or interactive features that the available Linux players cannot reproduce. [Compatibility notes](docs/compatibility.md) cover the optional private shader overlays, legacy 3D playback and test tools.

## Development and credits

Run `python3 -m unittest discover -v` with the Python dependencies installed. The offline tests use temporary folders and a simulated player for UI interactions.

This independent Linux fork builds on [the upstream project](https://github.com/Maxnights/simple-linux-wallpaperengine-gui/tree/43ae644754a0a5e96c8ddb9077843643b74f9acc). Thanks to the original GUI contributors and the linux-wallpaperengine developers. See [LICENSE](LICENSE) for the GPLv3 license. The screenshots show an example collection. Wallpaper artwork belongs to its respective creators. Steam content, project files, compatibility prefixes and the Wallpaper Engine player are not distributed with this app.
