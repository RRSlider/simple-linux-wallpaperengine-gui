"""Sample a dedicated headless Sway output, one wallpaper at a time."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import time

from PIL import Image, ImageChops
import process_manager as pm
from compat import PROJECTS, resolve


def check(key, output):
    if not resolve(key) or Path(key).name != key:
        raise ValueError("Unknown project")
    pm.LOG_DIR = output
    pm.LOG_FILE = output / (key + "-playback.log")
    manager = pm.WallpaperProcessManager()
    try:
        proc = manager.start([
            "linux-wallpaperengine", "--screen-root", "HEADLESS-1", "--bg", key,
            "--silent", "--layer", "bottom", "--scaling", "fill",
            "--assets-dir", str(PROJECTS.parent / "assets"), "--no-fullscreen-pause"])
        start = time.monotonic()
        frames = []
        for seconds in (3, 3.173, 4.391, 9):
            time.sleep(max(0, start + seconds - time.monotonic()))
            if proc.poll() is not None:
                return f"Player exited ({proc.returncode})"
            target = output / f"{key}-{seconds}.png"
            subprocess.run(["grim", "-o", "HEADLESS-1", str(target)], check=True, timeout=5)
            with Image.open(target) as frame:
                frames.append(frame.convert("RGB"))
        if all(frame.getcolors(1) is not None for frame in frames):
            return "Both samples uniform"
        if any(ImageChops.difference(frames[0], frame).getbbox() for frame in frames[1:]):
            return "Different frames"
        return "No change between samples"
    finally:
        manager.stop()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("keys", nargs="+")
    args = parser.parse_args()
    if not os.getenv("SWAYSOCK") or not os.getenv("WAYLAND_DISPLAY"):
        parser.error("Run inside a dedicated headless Sway session")
    displays = json.loads(subprocess.check_output(["swaymsg", "-t", "get_outputs", "-r"]))
    if [d["name"] for d in displays] != ["HEADLESS-1"]:
        parser.error("Only a single virtual HEADLESS-1 output is supported")
    output = Path("checks").resolve()
    output.mkdir(exist_ok=True)
    for key in args.keys:
        try:
            print(key, check(key, output), flush=True)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(key, str(exc), flush=True)
