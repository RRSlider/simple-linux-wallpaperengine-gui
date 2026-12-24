#!/usr/bin/env bash
set -eu
cd -- "$(dirname -- "$0")"
python=python3
if [[ -x .venv/bin/python ]]; then
    python=.venv/bin/python
fi
if ! command -v linux-wallpaperengine >/dev/null 2>&1; then
    printf '%s\n' 'Put linux-wallpaperengine on PATH first. See README.md.' >&2
    exit 1
fi
exec "$python" picker.py "$@"
