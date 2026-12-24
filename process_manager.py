import os
import pathlib
import shlex
from compat import desktop_player, prepare_scene
from contextlib import ExitStack
from datetime import datetime
import subprocess
import time
import logging

LOG_DIR = pathlib.Path(
    os.getenv("XDG_STATE_HOME", os.path.expanduser("~/.local/state"))
) / "linux-wallpaperengine-gui" / "logs"
LOG_FILE = LOG_DIR / "wallpaperengine.log"

class WallpaperProcessManager:
    def __init__(self):
        self.web_audio = False
        self.idle_visuals = False
        self._resources = ExitStack()
        self._proc = None
        self._log_path = None
        self._log_handle = None
        self._expected_stop = False

    def start(self, cmd):
        with ExitStack() as resources:
            player_cmd = desktop_player(cmd, self.web_audio, self.idle_visuals)
            prepare_scene(player_cmd, resources)
            if self._proc is not None:
                self.stop()
            self._expected_stop = False
            self._proc, self._log_path, self._log_handle = start_wallpaper_process(cmd, player_cmd)
            self._resources = resources.pop_all()
            self._day_command = (list(cmd) if '--bg' in cmd and '--screen-root' in cmd
                                 and cmd[cmd.index('--bg') + 1] == '2273022067' else None)
            self._hour = datetime.now().hour
        return self._proc

    def stop(self, timeout=1):
        self._expected_stop = True
        stopped = stop_process(self._proc, self._log_handle, timeout=timeout)
        self._proc = None
        self._log_handle = None
        self._log_path = None
        self._resources.close()
        return stopped

    def is_running(self):
        return self._proc is not None

    def log_path(self):
        return self._log_path or LOG_FILE

    def check(self):
        if self._proc is None:
            return None
        returncode = self._proc.poll()
        if returncode is None:
            if self._day_command and self._hour != datetime.now().hour:
                try:
                    self.start(self._day_command)
                except (OSError, ValueError):
                    self._day_command = None
                    logging.exception("Could not refresh time-of-day layers")
            return None
        close_log_handle(self._log_handle)
        self._resources.close()
        log_path = self._log_path
        expected = self._expected_stop
        self._proc = None
        self._log_handle = None
        self._log_path = None
        self._expected_stop = False
        return {
            "returncode": returncode,
            "log_path": log_path,
            "expected": expected,
        }


def ensure_log_dir():
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
    except Exception as e:
        logging.error("Failed to create log directory: %s", e)
    return LOG_DIR


def open_wallpaper_log(cmd):
    ensure_log_dir()
    log_handle = open(LOG_FILE, "a", encoding="utf-8")
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    log_handle.write(f"\n[{timestamp}] command: {shlex.join(cmd)}\n")
    log_handle.flush()
    return LOG_FILE, log_handle


def close_log_handle(log_handle):
    if log_handle is None:
        return
    try:
        log_handle.flush()
        log_handle.close()
    except Exception:
        pass


def web_environment(player_cmd):
    """Keep WebEngine compositing changes local to affected players."""
    if (len(player_cmd) >= 3 and pathlib.Path(player_cmd[0]).name == 'web-player'
            and pathlib.Path(player_cmd[2]).parent.name in {'838533010', '3852177489'}
            and 'QTWEBENGINE_CHROMIUM_FLAGS' not in os.environ):
        return dict(os.environ, QTWEBENGINE_CHROMIUM_FLAGS='--disable-gpu-compositing')
    return None


def start_wallpaper_process(cmd, player_cmd):
    log_path, log_handle = open_wallpaper_log(cmd)
    if player_cmd != cmd:
        log_handle.write("Compatibility player: " + pathlib.Path(player_cmd[0]).name + "\n")
        log_handle.flush()
    try:
        proc = subprocess.Popen(
            player_cmd,
            env=web_environment(player_cmd),
            stdout=log_handle,
            stderr=subprocess.STDOUT,
            text=True,
        )
        return proc, log_path, log_handle
    except Exception:
        close_log_handle(log_handle)
        raise


def stop_process(proc, log_handle=None, timeout=1):
    if proc is None:
        close_log_handle(log_handle)
        return False
    reason = None
    try:
        if len(proc.args) > 1 and str(proc.args[1]).endswith("/legacy.py"):
            timeout = max(timeout, 5)
        if proc.poll() is None:
            proc.terminate()
        code = proc.wait(timeout=timeout)
        if code == 0:
            return True
        reason = f"Player exit code {code}"
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
        reason = "Player timed out and required a forced stop"
    except OSError as exc:
        reason = str(exc)
    finally:
        if log_handle and reason:
            log_handle.write(reason + "\n")
        close_log_handle(log_handle)
    return False
