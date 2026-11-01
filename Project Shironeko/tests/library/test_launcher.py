"""The launcher (component C-17, step 50): a double-click opens the window from any folder with no
console, and every start and every failure is written where a person will look (FL-45, FL-46).

Shironeko.cmd sits beside the README and starts ``pythonw -m shironeko.gui``; the Python half,
shironeko.gui.launch, logs the start and shows a failure before the window can.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys

import pytest
from shironeko.gui import launch
from shironeko.paths import PROJECT_ROOT

LAUNCHER = PROJECT_ROOT.parent / "Shironeko.cmd"


@pytest.fixture(autouse=True)
def _log_here(tmp_path, monkeypatch):
    monkeypatch.setenv("SHIRONEKO_LOG_DIR", str(tmp_path / "log"))
    yield
    launch.close_log()


def _log(tmp_path) -> str:
    return (tmp_path / "log" / launch.LOG_NAME).read_text(encoding="utf-8")


def test_the_launcher_names_the_projects_own_python_and_quotes_every_path():
    text = LAUNCHER.read_text(encoding="utf-8")
    assert "%~dp0" in text, "it runs from its own folder, wherever the workspace is copied"
    assert r"Dependencies\.venv\Scripts\pythonw.exe" in text, "the project's own Python, no console"
    assert "-m shironeko.gui" in text
    assert re.search(r'if exist "%PYW%"', text), "it checks the Python is there before starting it"
    assert re.search(r'echo .*"%PYW%"', text), "and says where it looked when it is not"
    for line in text.splitlines():
        code = line.strip()
        if not code or code.lower().startswith(("rem", "::", "echo")):
            continue
        bare = re.sub(r'"[^"]*"', "", code)
        assert not re.search(r"%(HERE|PYW|~dp0)", bare), f"a path outside quotes: {line}"
    assert b"\r\n" in LAUNCHER.read_bytes(), (
        "cmd reads its lines in CRLF (.gitattributes keeps them)"
    )


def test_the_window_starts_and_logs_its_start(tmp_path):
    tk = pytest.importorskip("tkinter")
    try:
        tk.Tk().destroy()
    except tk.TclError as e:
        pytest.skip(f"no display to open a window on: {e}")
    assert launch.main(["--close-after", "0.5"]) == 0
    log = _log(tmp_path)
    assert "start (timed)" in log and "window opened" in log and "window closed" in log
    assert str(PROJECT_ROOT) in log, "the start names where the project is"


def test_a_failure_at_start_is_logged_and_shown(tmp_path, monkeypatch):
    from shironeko.gui import app as gui

    class Broken:
        def __init__(self, **_kwargs):
            raise RuntimeError("the display went away")

    shown: list[str] = []
    monkeypatch.setattr(gui, "App", Broken)
    monkeypatch.setattr(launch, "show_error", shown.append)
    assert launch.main([]) == 1
    log = _log(tmp_path)
    assert "the display went away" in log and "Traceback" in log
    assert "What to do: " + launch.WHAT_TO_DO in log
    assert shown and "the display went away" in shown[0]
    assert launch.WHAT_TO_DO in shown[0] and str(launch.log_path()) in shown[0]


def test_the_launcher_works_from_another_folder(tmp_path):
    pytest.importorskip("tkinter")
    env = {**os.environ, "SHIRONEKO_LOG_DIR": str(tmp_path / "log")}
    out = subprocess.run(
        [sys.executable, "-m", "shironeko.gui", "--check"],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    assert "check passed" in out.stdout and "check passed" in _log(tmp_path)
    assert f"working folder {tmp_path}" in _log(tmp_path)


def test_the_log_holds_no_invoice_and_keeps_to_its_size(tmp_path):
    assert launch.main(["--check"]) == 0
    log = _log(tmp_path)
    assert "start (check)" in log and "check passed" in log
    handler = launch.logger().handlers[0]
    assert handler.maxBytes == launch.LOG_BYTES and handler.backupCount == launch.LOG_KEEP
