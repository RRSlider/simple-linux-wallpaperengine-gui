# Changes in this fork

## 1.0.0

First Linux release of this fork, based on [the upstream GUI](https://github.com/Maxnights/simple-linux-wallpaperengine-gui/commit/43ae644754a0a5e96c8ddb9077843643b74f9acc).

### Library and controls

- Added a thumbnail grid with favorites, title and ID search, sorting, a playing indicator and a compact playback bar.
- Separated the selected card from the playing project. Sorting, refreshing and favoriting preserve the saved wallpaper. Hidden search results cannot be applied from the grid.
- Added keyboard activation, shortcuts, translated controls in six languages, numeric volume and FPS labels, and scrollable settings.
- Added manual folders, file watching, queued rescans and duplicate detection. The picker checks for missing projects and dependencies before replacing playback.
- Delayed saving until the player survives startup. Added atomic profile writes, safer display restoration, stale property response handling and cleanup of app-owned player processes.

### Playback

- Added a Qt WebEngine player with the KDE desktop role on Wayland. Improved Peek at Desktop behavior, pointer handling, mute, web presets and per-project property overrides.
- Added optional output-level visualization and idle behavior for selected visualizers. Fixed a missing particle buffer in a legacy web visualizer and its presets.
- Changed the initial native scaling mode to Fill to avoid extended top and bottom edges on wider source images. Existing explicit Fit and Stretch preferences are retained.
- Added temporary scene fixes for rotated animation frames, missing frame times, time-of-day layers and selected shaders. Optional private overlays restore particle effects for recognized revisions.
- Added an optional Proton bridge for selected 3D projects that require the installed Wallpaper Engine player.

### Distribution and limitations

- Ships a Linux x86-64 archive and source. The upstream distribution-specific installers and autostart files are omitted. Use the local launcher or build the helpers on your distribution.
- Includes offline regression tests and optional playback diagnostics. Volumetric lighting, some web scripts, media services and 3D controls still have limitations. Extra effects can increase graphics load.
