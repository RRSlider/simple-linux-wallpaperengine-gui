"""Display a local scene through a separate Proton desktop and layer-shell surface."""

from pathlib import Path
import shutil
import json, os, secrets, signal, struct, subprocess as sp, sys, time, tempfile, select, fcntl
from compat import HERE, STEAM, PROJECTS, WORKSHOP

ROOT = HERE / "legacy-runtime"
ENGINE = ROOT / "engine"
PREFIX = ROOT / "prefix"
PROTON = STEAM / "common/Proton - Experimental"
BUNDLED = {
    "arsenal",
    "audiophile",
    "demon_core",
    "dna_fragment",
    "fantasticcar",
    "neon_sunset",
    "ricepod",
    "techno",
}


def eligible(folder):
    folder = Path(folder).resolve()
    if folder.parent == (PROJECTS / "defaultprojects").resolve():
        return folder.name in BUNDLED
    selections = HERE / "scene-fallbacks.txt"
    return (folder.parent == WORKSHOP.resolve() and folder.name.isdecimal()
            and selections.is_file() and folder.name in selections.read_text().splitlines())


def available(folder):
    if not (ROOT / "ready").is_file() or not eligible(folder):
        return False
    if not all(shutil.which(name) for name in ("kwin_wayland", "dbus-run-session", "Xwayland")):
        return False
    if not all(path.is_file() and os.access(path, os.X_OK)
               for path in (HERE / "bridge", PROTON / "proton", PROTON / "files/bin/wineserver")):
        return False
    if folder.parent == (PROJECTS / "defaultprojects").resolve() and not (
            ENGINE / "projects/defaultprojects" / folder.name / "project.json").is_file():
        return False
    return ((ENGINE / "wallpaper64.exe").is_file() and (ENGINE / "config.json").is_file()
            and (PREFIX / "pfx/drive_c").is_dir() and (ENGINE / "assets").is_dir())


def prepare():
    """Publish only a complete private player. Its UI and shader caches are writable."""
    if os.path.lexists(ROOT):
        raise SystemExit("Move the existing legacy-runtime directory aside first.")
    with tempfile.TemporaryDirectory(dir=HERE) as tmp:
        staged = Path(tmp) / "legacy-runtime"
        populate(staged)
        (staged / "ready").touch()
        staged.rename(ROOT)


def populate(staged):
    src = PROJECTS.parent
    if (
        not (src / "distribution/wallpaper64.exe").exists()
        or not (PROTON / "proton").exists()
    ):
        raise SystemExit("Install the Steam player and Proton Experimental first")
    original_prefix = STEAM / "compatdata/431960"
    if not (original_prefix / "pfx/drive_c").is_dir():
        raise SystemExit("A local Wallpaper Engine compatibility prefix is required.")
    staged.mkdir(mode=0o700)
    engine = staged / "engine"
    # Keep these copies private. The player writes caches to assets, UI
    # and project directories during an ordinary launch.
    for name in ("distribution", "assets", "locale", "projects/defaultprojects", "ui"):
        folder = src / name
        if not folder.is_dir() or folder.is_symlink() or any(p.is_symlink() for p in folder.rglob("*")):
            raise SystemExit(f"Expected an installed local {name} directory without links.")
        target = engine if name == "distribution" else engine / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if name == "ui":
            shutil.copytree(folder, target, ignore=shutil.ignore_patterns("thumbnails", "uicache"))
        else:
            sp.run(["cp", "-a", "--reflink=auto", folder, target], check=True)
    sp.run(["cp", "-a", "--reflink=auto", original_prefix, staged / "prefix"], check=True)
    user = dict(
        hasshownwelcomedialog=True,
        fps=24,
        autostart=False,
        playbackmaximized="run",
        playbackfullscreen="run",
        videoaudiooutput=False,
        mediaintegration=False,
    )
    config = {
        "?installdirectory": "Z:" + str(ENGINE),
        "steamuser": {"general": {"user": user}, "version": 6},
    }
    (engine / "config.json").write_text(json.dumps(config))


def authority(path):
    # Use a fresh local-only X cookie for each private display.
    data = struct.pack("!H", 65535)
    for field in [b"", b"", b"MIT-MAGIC-COOKIE-1", secrets.token_bytes(16)]:
        data += struct.pack("!H", len(field)) + field
    path.write_bytes(data)


def stop(*args):
    raise SystemExit(0)


def launch(screen, project, fps="30", mouse="mouse"):
    project = Path(project).resolve()
    if project.name != "project.json" or not available(project.parent):
        raise ValueError("Unexpected project or incomplete runtime")
    if project.parent.parent == (PROJECTS / "defaultprojects").resolve():
        project = ENGINE / "projects/defaultprojects" / project.parent.name / project.name
    lock = (ROOT / "running").open("w")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    signal.signal(signal.SIGTERM, stop)
    width, height = map(
        int,
        sp.check_output(
            [HERE / "bridge", screen, "--size"], text=True, timeout=5
        ).split(),
    )
    fps = str(max(1, min(60, int(fps))))
    config = ENGINE / "config.json"
    settings = json.loads(config.read_text(encoding="utf-8-sig"))
    settings["steamuser"]["general"]["user"]["fps"] = int(fps)
    tmpconfig = config.with_suffix(".stage")
    tmpconfig.write_text(json.dumps(settings))
    tmpconfig.replace(config)
    w, h = str(width + 20), str(height + 50)
    with tempfile.TemporaryDirectory(dir=os.environ["XDG_RUNTIME_DIR"]) as tmp:
        auth = Path(tmp) / "auth"
        authority(auth)
        socket = "we-private-" + secrets.token_hex(6)
        env = dict(
            os.environ,
            XDG_CONFIG_HOME=tmp,
            PULSE_SERVER="unix:" + tmp + "/disabled-audio",
            WAYLAND_DISPLAY=socket,
            XAUTHORITY=str(auth),
        )
        env.pop("DISPLAY", None)
        procs = []

        def run(args, **kwargs):
            proc = sp.Popen(args, start_new_session=True, **kwargs)
            procs.append(proc)
            return proc

        bridge = None
        wine = None
        try:
            run(
                [
                    "dbus-run-session",
                    "--",
                    "kwin_wayland",
                    "--virtual",
                    "--width",
                    w,
                    "--height",
                    h,
                    "--no-lockscreen",
                    "--socket",
                    socket,
                ],
                env=env,
            )
            for _ in range(100):
                if (Path(os.environ["XDG_RUNTIME_DIR"]) / socket).exists():
                    break
                time.sleep(0.05)
            r, writer = os.pipe()
            run(
                [
                    "Xwayland",
                    "-displayfd",
                    str(writer),
                    "-geometry",
                    w + "x" + h,
                    "-nolisten",
                    "tcp",
                    "-auth",
                    str(auth),
                ],
                pass_fds=[writer],
                env=env,
            )
            os.close(writer)
            if not select.select([r], [], [], 8)[0]:
                raise RuntimeError("Virtual display timed out")
            number = os.read(r, 64).decode().strip()
            os.close(r)
            if not number.isdecimal():
                raise RuntimeError("No private X display")
            display = ":" + number
            wine = dict(
                env,
                DISPLAY=display,
                STEAM_COMPAT_CLIENT_INSTALL_PATH=str(STEAM.parent),
                STEAM_COMPAT_DATA_PATH=str(PREFIX),
                WINEDEBUG="-all",
            )
            wine.pop("WAYLAND_DISPLAY", None)
            target = "Z:" + str(project).replace("/", "\\")
            run(
                [
                    PROTON / "proton",
                    "run",
                    ENGINE / "wallpaper64.exe",
                    "-silent",
                    "-control",
                    "openWallpaper",
                    "-file",
                    target,
                    "-playInWindow",
                    "WE-Playback",
                    "-width",
                    str(width),
                    "-height",
                    str(height),
                    "-x",
                    "0",
                    "-y",
                    "0",
                ],
                env=wine,
                cwd=ENGINE,
            )
            bridge = run(
                [HERE / "bridge", screen, display, fps, mouse],
                env=dict(os.environ, XAUTHORITY=str(auth), QT_FORCE_STDERR_LOGGING="1"),
            )
            while all(p.poll() is None for p in procs):
                time.sleep(0.2)
            if any(p.returncode not in (None, 0) for p in procs):
                raise RuntimeError("Playback process stopped")
        finally:
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            if bridge is not None and bridge.poll() is None:
                bridge.terminate()
                try:
                    bridge.wait(timeout=0.6)
                except sp.TimeoutExpired:
                    bridge.kill()
            if wine:
                try:
                    sp.run(
                        [PROTON / "files/bin/wineserver", "-k"],
                        env=dict(wine, WINEPREFIX=str(PREFIX / "pfx")),
                        timeout=2,
                    )
                except (OSError, sp.TimeoutExpired):
                    pass
            for sig in (signal.SIGTERM, signal.SIGKILL):
                for p in reversed(procs):
                    try:
                        os.killpg(p.pid, sig)
                    except ProcessLookupError:
                        pass
                time.sleep(0.15)
            for p in procs:
                p.wait()


if __name__ == "__main__":
    if sys.argv[1:] == ["--prepare"]:
        prepare()
    else:
        launch(*sys.argv[1:])
