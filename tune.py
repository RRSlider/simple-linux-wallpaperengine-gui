"""Opt in to the soft-blending fix only after a successful comparison."""
from pathlib import Path
import os
import subprocess
import time
import tempfile

from PIL import Image
from compat import HERE, PROJECTS, WORKSHOP, read
from overlay import build

def sample(folder, assets, dest):
    cmd = ["linux-wallpaperengine", "--screen-root", "Virtual-0", "--bg", folder.name,
           "--silent", "--layer", "bottom", "--scaling", "fill", "--assets-dir",
           str(assets), "--no-fullscreen-pause", "--screenshot", str(dest),
           "--screenshot-delay", "40"]
    log = dest.with_suffix(".log")
    with log.open("w") as out, subprocess.Popen(cmd, stdout=out, stderr=out) as proc:
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline and proc.poll() is None:
                if dest.exists() and dest.read_bytes()[-8:-4] == b'IEND':
                    break
                time.sleep(.06)
        finally:
            if proc.poll() is None:
                proc.kill()
    return log.read_text(errors="replace")


def main():
    assets = PROJECTS.parent / "assets"
    private = HERE / "assets"
    if not private.exists():
        build(assets, private)
    accepted = []
    for folder in sorted(WORKSHOP.iterdir()):
        if not folder.name.isdecimal() or not (folder / "project.json").exists():
            continue
        if read(folder).get("type", "").lower() != "scene":
            continue
        with tempfile.TemporaryDirectory() as tmp:
            before = sample(folder, assets, Path(tmp) / "before.png")
            if "SOFTBLEND_DEPTH_SAMPLER" not in before:
                continue
            frame = Path(tmp) / "after.png"
            after = sample(folder, private, frame)
            if after.count("Failed to setup object") >= before.count("Failed to setup object"):
                continue
            try:
                with Image.open(frame) as img:
                    colors = img.convert("RGB").resize((160, 90)).getextrema()
                if max(hi for lo, hi in colors) > 5 and any(lo != hi for lo, hi in colors):
                    accepted.append(folder.name)
                    print("Improved", folder.name, flush=True)
            except OSError:
                continue
    if accepted:
        target = HERE / "fixed.txt"
        target.with_suffix(".tmp").write_text("\n".join(accepted)+"\n")
        target.with_suffix(".tmp").replace(target)
    print(len(accepted), "improved scenes")


if __name__ == "__main__":
    if os.getenv("WAYLAND_DISPLAY") != "we-audit":
        raise SystemExit("Start the separate virtual display first")
    main()
