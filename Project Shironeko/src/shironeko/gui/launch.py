"""The launcher's half in Python (component C-17): start the window, log every start and every
failure, and show a failure that happens before the window can (FL-45).

Shironeko.cmd, beside the README, starts this with the environment's pythonw -- no console -- so
whatever goes wrong must be said somewhere a person will look: the log, always, and a message box
when there is no window yet to say it in.

    python -m shironeko.gui                  open the window
    python -m shironeko.gui --check          check that it could open, open nothing, and log it
    python -m shironeko.gui --close-after 2  open it and close it two seconds later

The log is %LOCALAPPDATA%\\Shironeko\\shironeko.log on Windows (~/.shironeko elsewhere), or the
folder SHIRONEKO_LOG_DIR names. It keeps three files of a megabyte each, and holds no invoice: a
start, the versions, where the project is, and an error's traceback with what to do.
"""

from __future__ import annotations

import argparse
import logging
import logging.handlers
import os
import platform
import sys
import traceback
from pathlib import Path
from typing import Any

LOG_NAME = "shironeko.log"
LOG_BYTES = 1_000_000
LOG_KEEP = 3
WHAT_TO_DO = (
    "Open the log to read what failed. If it names a missing package, recreate the environment "
    "as the README describes; if it names the display, start Shironeko from your own desktop "
    "session; otherwise send the log to whoever looks after the project. No invoice is in it."
)


def log_dir() -> Path:
    """Where the log lives: SHIRONEKO_LOG_DIR, else %LOCALAPPDATA%\\Shironeko, else ~/.shironeko."""
    if os.environ.get("SHIRONEKO_LOG_DIR"):
        return Path(os.environ["SHIRONEKO_LOG_DIR"]).expanduser()
    if os.environ.get("LOCALAPPDATA"):
        return Path(os.environ["LOCALAPPDATA"]) / "Shironeko"
    return Path.home() / ".shironeko"


def log_path() -> Path:
    return log_dir() / LOG_NAME


def logger() -> logging.Logger:
    """The launcher's log, opened once per process and kept to three files of a megabyte."""
    log = logging.getLogger("shironeko.launch")
    target = str(log_path())
    if not any(getattr(h, "baseFilename", None) == target for h in log.handlers):
        for h in list(log.handlers):
            log.removeHandler(h)
            h.close()
        log_dir().mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            target, maxBytes=LOG_BYTES, backupCount=LOG_KEEP, encoding="utf-8"
        )
        handler.setFormatter(logging.Formatter("%(asctime)s  %(levelname)-7s  %(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)
        log.propagate = False
    return log


def close_log() -> None:
    log = logging.getLogger("shironeko.launch")
    for h in list(log.handlers):
        log.removeHandler(h)
        h.close()


def log_start(mode: str) -> None:
    from shironeko.paths import PROJECT_ROOT

    logger().info(
        "start (%s): Python %s on %s, %s; project %s; working folder %s",
        mode,
        platform.python_version(),
        platform.system(),
        sys.executable,
        PROJECT_ROOT,
        Path.cwd(),
    )


def log_error(error: BaseException, tb: Any = None) -> None:
    """An error, its traceback and what to do, written to the log."""
    text = "".join(traceback.format_exception(type(error), error, tb or error.__traceback__))
    logger().error("%s\n%s\nWhat to do: %s", error, text.rstrip(), WHAT_TO_DO)


def start_failure(error: BaseException) -> str:
    """What a failure before the window opens says: what failed, what to do, where the log is."""
    return f"Shironeko could not start: {error}\n\n{WHAT_TO_DO}\n\nThe log: {log_path()}"


def show_error(text: str) -> None:
    """A message box for an error before the window exists: Tk's if it can make one, else
    Windows' own, else the console's error stream."""
    try:
        import tkinter as tk
        from tkinter import messagebox

        root = tk.Tk()
        root.withdraw()
        messagebox.showerror("Shironeko", text, parent=root)
        root.destroy()
        return
    except Exception:  # noqa: BLE001 -- no display, or no Tk: try the next way to be seen
        pass
    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, text, "Shironeko", 0x10)
            return
        except (AttributeError, OSError):
            pass
    print(text, file=sys.stderr)


def sharp_text() -> None:
    """Ask Windows for the screen's own pixels, so text is sharp on a scaled screen; every size in
    the window follows the font, never a count of pixels, so nothing else changes."""
    if sys.platform.startswith("win"):
        try:
            import ctypes

            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


def check() -> list[str]:
    """What the window needs, checked without opening it: the problems found, none if it can."""
    problems = []
    try:
        import tkinter  # noqa: F401
    except ImportError as e:
        problems.append(f"Tk is not available to this Python: {e}")
    for module in (
        "shironeko.gui.app",
        "shironeko.gui.model",
        "shironeko.data.readers",
        "shironeko.cycle",
    ):
        try:
            __import__(module)
        except Exception as e:  # noqa: BLE001 -- every failure to import is a reason not to start
            problems.append(f"{module} cannot be imported: {e}")
    from shironeko.paths import PROJECT_ROOT

    if not (PROJECT_ROOT / "src" / "shironeko").is_dir():
        problems.append(f"the project is not where it should be: {PROJECT_ROOT}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m shironeko.gui", description=__doc__.split("\n\n")[0]
    )
    parser.add_argument(
        "--check", action="store_true", help="check that the window could open, open nothing"
    )
    parser.add_argument(
        "--close-after", type=float, metavar="SECONDS", help="open the window, then close it"
    )
    args = parser.parse_args(argv)
    mode = "check" if args.check else ("timed" if args.close_after else "window")
    try:
        log_start(mode)
        if args.check:
            problems = check()
            for p in problems:
                logger().error("check: %s", p)
            logger().info("check %s", "failed" if problems else "passed")
            print("check passed" if not problems else "check failed:\n  " + "\n  ".join(problems))
            return 1 if problems else 0
        from shironeko.gui.app import App

        sharp_text()
        window = App(splash=True)
        logger().info("window opened")

        def callback_error(_kind: Any, value: BaseException, tb: Any) -> None:
            # an error once the window is open is said in the window, and written to the log
            log_error(value, tb)
            window.toast(
                f"Something went wrong: {value}\n\nIt is written to the log, {log_path()}: open it "
                "to read what failed.",
                seconds=8.0,
                error=True,
            )

        window.report_callback_exception = callback_error
        if args.close_after:
            window.after(int(args.close_after * 1000), window.destroy)
        window.mainloop()
        logger().info("window closed")
        return 0
    except Exception as e:  # noqa: BLE001 -- a launcher without a console must say every failure
        log_error(e)
        show_error(start_failure(e))
        return 1
    finally:
        close_log()


__all__ = [
    "WHAT_TO_DO",
    "check",
    "log_dir",
    "log_error",
    "log_path",
    "logger",
    "main",
    "sharp_text",
    "show_error",
    "start_failure",
]
