"""Smoke-test the GUI on a separate virtual Wayland output."""
import os
import argparse
import hashlib
import time
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

from PIL import Image
import process_manager as pm
from compat import PROJECTS, desktop_player
from wallpaper_gui import WallpaperApp

OUT = Path("checks").resolve()


class Library:
    get_steam_workshop_dirs = WallpaperApp.get_steam_workshop_dirs


def uses_bridge(key):
    try:
        cmd = desktop_player(["linux-wallpaperengine", "--screen-root", "Virtual-0", "--bg", key])
        return len(cmd) > 1 and cmd[1].endswith("/legacy.py")
    except (OSError, ValueError, TypeError, AttributeError, KeyError):
        return False


def check(item, idle_visuals=False):
    key = item["id"]
    stem = key if Path(key).name == key else hashlib.sha256(key.encode()).hexdigest()
    log = OUT / (stem + ".log")
    pm.LOG_DIR, pm.LOG_FILE = OUT, log
    screen = "Virtual-0"
    target = OUT / (stem + ".png")
    prefix = OUT / stem
    os.environ["WE_TEST_FRAMES"] = str(prefix)
    os.environ["QT_FORCE_STDERR_LOGGING"] = "1"
    cmd = ["linux-wallpaperengine", "--screen-root", screen, "--bg", key,
           "--silent", "--layer", "bottom", "--scaling", "fill",
           "--assets-dir", str(PROJECTS.parent/"assets"), "--no-fullscreen-pause",
           "--screenshot", str(target), "--screenshot-delay", "30"]
    final = OUT / (stem + "-4000.png")
    early = OUT / (stem + "-2500.png")
    for f in (target, early, final):
        f.unlink(missing_ok=True)
    manager = pm.WallpaperProcessManager()
    manager.idle_visuals = idle_visuals
    try:
        proc = manager.start(cmd)
        deadline = time.monotonic() + 22
        while proc.poll() is None and time.monotonic() < deadline:
            if target.exists() and target.read_bytes()[-8:-4] == b'IEND':
                break
            time.sleep(.06)
        clean = manager.stop(timeout=5)
        for sample in (final, early):
            if sample.exists():
                with Image.open(sample) as im:
                    varied = im.convert("RGB").getcolors(1) is None
                if varied or not target.exists():
                    sample.replace(target)
                if varied:
                    break
        with Image.open(target) as im:
            colors = 2 if im.convert("RGB").getcolors(1) is None else 1
        result = "Frame captured" if colors > 1 else "Single color"
        if not clean:
            result += f" (shutdown failed, exit {proc.returncode})"
    except ValueError as exc:
        result = str(exc)
    except Exception as exc:
        result = "No usable frame (" + type(exc).__name__ + ")"
    finally:
        if manager.is_running():
            manager.stop(timeout=5)
    return (key, item["title"], result)


if __name__ == "__main__":
    if os.getenv("WAYLAND_DISPLAY") != "we-audit":
        raise SystemExit("Use the dedicated virtual compositor described in README.md")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--idle-visuals", action="store_true")
    args = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    ordinary, legacy = [], []
    for item in WallpaperApp.scan_logic(Library())[0]:
        (legacy if uses_bridge(item["id"]) else ordinary).append(item)
    with (OUT/"results.jsonl").open("w") as results:
        def append(row):
            print(json.dumps(row, ensure_ascii=False), file=results, flush=True)
            print(row[0], row[2], flush=True)
        with ProcessPoolExecutor(3) as pool:
            jobs = [pool.submit(check, item, args.idle_visuals) for item in ordinary]
            for job in as_completed(jobs):
                append(job.result())
        for item in legacy:
            append(check(item, args.idle_visuals))
