"""Prepare an optional private shader overlay for tested Workshop scenes."""
import hashlib
import os
import tempfile
from pathlib import Path
from compat import HERE, PROJECTS, WORKSHOP
from overlay import build

def matches(workshop, revisions):
    """Use the exact tested packages. Skip updated, incomplete and linked files."""
    sizes = {}
    for line in revisions.read_text(encoding="ascii").splitlines():
        size, digest = line.split()
        sizes.setdefault(int(size), set()).add(digest)
    keys = []
    if not workshop.is_dir():
        return keys
    for folder in sorted(workshop.iterdir()):
        if not folder.name.isdecimal() or folder.is_symlink():
            continue
        package = folder / "scene.pkg"
        try:
            if not (folder / "project.json").is_file() or package.is_symlink() or not package.is_file():
                continue
            expected = sizes.get(package.stat().st_size)
            if not expected:
                continue
            with package.open("rb") as stream:
                checksum = hashlib.file_digest(stream, "sha256").hexdigest()
            if checksum in expected:
                keys.append(folder.name)
        except OSError:
            continue
    return keys


def main():
    target = HERE / 'assets'
    selection = HERE / 'fixed.txt'
    if any(os.path.lexists(p) for p in (target, selection)):
        raise SystemExit('Existing custom assets or selection found. Leave them in place or move them aside first.')
    keys = matches(WORKSHOP, HERE / "effect-revisions.txt")
    if not keys:
        raise SystemExit('No matching Workshop projects installed.')
    source = PROJECTS.parent / 'assets'
    if not source.is_dir() or any(p.is_symlink() for p in source.rglob('*')):
        raise SystemExit('Expected a local Steam assets directory without symbolic links.')
    with tempfile.TemporaryDirectory(dir=HERE) as scratch:
        private = Path(scratch)/'assets'
        build(source, private)
        private.rename(target)
        with selection.open('x') as f:
            f.write('\n'.join(keys)+'\n')
    print(f'Enabled private assets for {len(keys)} installed projects.')


if __name__ == '__main__':
    main()
