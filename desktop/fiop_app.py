"""Fiop as a double-click app for Mac and Windows (built by desktop/build.py).

When it is opened it:
1. keeps the user's data in their own app-data folder (FIOP_DATA_DIR):
   Mac ~/Library/Application Support/Fiop, Windows %APPDATA%\\Fiop;
2. opens the browser and stops if Fiop is already running;
3. otherwise starts Fiop on http://127.0.0.1:8000 (this computer only; the
   next free port up to 8010 when 8000 is taken) and opens the browser;
4. shows that it is running: on a Mac an icon in the Dock (click it to open
   Fiop, Quit to stop), on Windows an icon by the clock (click it to open
   Fiop, right-click > Quit Fiop to stop).

`Fiop --mcp` starts the Claude connection instead (MCP.md).
Messages go to fiop.log in the data folder: the app has no window to show them.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import threading
import time
import traceback
import urllib.request
from pathlib import Path

NAME = "Fiop"
HOST = "127.0.0.1"
PORTS = range(8000, 8011)
START_TIMEOUT = 120        # seconds; the first start after an install can be slow


def data_dir() -> Path:
    if os.environ.get("FIOP_DATA_DIR"):
        return Path(os.environ["FIOP_DATA_DIR"]).expanduser()
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return base / NAME


def _resource(name: str) -> Path:
    """A file bundled with the app (next to the code when run from source)."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[1]))
    return base / name


def _log_to(folder: Path) -> Path:
    """Send print() and errors to fiop.log (a double-clicked app has no console)."""
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / "fiop.log"
    try:
        if log.stat().st_size > 1_000_000:
            log.replace(folder / "fiop.old.log")
    except OSError:
        pass
    fh = open(log, "a", buffering=1, encoding="utf-8", errors="replace")
    fh.write(f"\n--- {NAME} started {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    if sys.stdout is None or not sys.stdout.isatty():
        sys.stdout = fh
    if sys.stderr is None or not sys.stderr.isatty():
        sys.stderr = fh
    return log


def alert(message: str) -> None:
    """A plain message box (the app has no window of its own)."""
    print(message, file=sys.stderr)
    try:
        if sys.platform == "darwin":
            subprocess.run(["osascript", "-e",
                            f"display alert {json.dumps(NAME + ' could not start')} "
                            f"message {json.dumps(message)} as critical"], timeout=300)
        elif sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.MessageBoxW(0, message, NAME, 0x10)
    except Exception:
        pass


def open_url(url: str) -> None:
    if os.environ.get("FIOP_NO_BROWSER"):
        return
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", url])
        elif sys.platform == "win32":
            os.startfile(url)  # type: ignore[attr-defined]
        else:
            import webbrowser
            webbrowser.open(url)
    except Exception:
        traceback.print_exc()


def open_folder(path: Path) -> None:
    try:
        if sys.platform == "darwin":
            subprocess.Popen(["open", str(path)])
        elif sys.platform == "win32":
            os.startfile(str(path))  # type: ignore[attr-defined]
    except Exception:
        traceback.print_exc()


def _fiop_at(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://{HOST}:{port}/healthz", timeout=2) as r:
            return r.status == 200 and json.loads(r.read()).get("ok") is True
    except Exception:
        return False


def _free(port: int) -> bool:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind((HOST, port))
        return True
    except OSError:
        return False
    finally:
        s.close()


def pick_port() -> tuple[int | None, bool]:
    """(port, already_running): a port where Fiop already answers, else the
    first free one. (None, False) when all are taken."""
    for port in PORTS:
        if _fiop_at(port):
            return port, True
        if _free(port):
            return port, False
    return None, False


class Fiop:
    """The web app running in a background thread."""

    def __init__(self, port: int, folder: Path, log: Path):
        self.port, self.folder, self.log = port, folder, log
        self.url = f"http://{HOST}:{port}"
        self.server = None
        self.thread: threading.Thread | None = None
        self.ready = threading.Event()
        self.failed: str | None = None

    def start(self) -> None:
        self.thread = threading.Thread(target=self._serve, name="fiop-server", daemon=True)
        self.thread.start()
        threading.Thread(target=self._open_when_ready, name="fiop-open", daemon=True).start()

    def _serve(self) -> None:
        try:
            import uvicorn
            from backend.main import app
            self.server = uvicorn.Server(uvicorn.Config(
                app, host=HOST, port=self.port, log_level="warning", access_log=False))
            self.server.run()
        except BaseException:
            traceback.print_exc()
            self.failed = traceback.format_exc(limit=1).strip().splitlines()[-1]
        finally:
            if not self.ready.is_set():
                self.failed = self.failed or "Fiop stopped while starting."

    def _open_when_ready(self) -> None:
        deadline = time.monotonic() + START_TIMEOUT
        while time.monotonic() < deadline and not self.failed:
            if self.server is not None and self.server.started:
                self.ready.set()
                print(f"{NAME} is running at {self.url}", file=sys.stderr)
                open_url(self.url)
                return
            time.sleep(0.2)
        alert(f"{self.failed or 'It took too long to start.'}\n\n"
              f"Details are in {self.log}. Try opening {NAME} again; if it keeps "
              f"failing, send that file to whoever gave you {NAME}.")
        os._exit(1)

    def open(self) -> None:
        if self.ready.is_set():
            print(f"Opening {self.url}", file=sys.stderr)
            open_url(self.url)

    def stop(self) -> None:
        if self.server is not None:
            self.server.should_exit = True
        if self.thread is not None:
            self.thread.join(timeout=5)


# ----------------------------------------------------------------- Mac
def run_mac(fiop: Fiop) -> None:
    """A Dock icon with a menu: click the icon to open Fiop, Quit to stop."""
    import objc
    from AppKit import (NSApplication, NSApplicationActivationPolicyRegular, NSMenu,
                        NSMenuItem, NSObject)
    from PyObjCTools import AppHelper

    class Delegate(NSObject):
        def applicationDidFinishLaunching_(self, note):
            fiop.start()

        def applicationShouldHandleReopen_hasVisibleWindows_(self, app, has_windows):
            fiop.open()             # the Dock icon was clicked, or Fiop opened again
            return False

        def applicationDockMenu_(self, app):
            return self.dock

        def applicationShouldTerminate_(self, app):
            fiop.stop()
            return 1                # NSTerminateNow

        @objc.IBAction
        def openFiop_(self, sender):
            fiop.open()

        @objc.IBAction
        def showData_(self, sender):
            open_folder(fiop.folder)

    app = NSApplication.sharedApplication()
    app.setActivationPolicy_(NSApplicationActivationPolicyRegular)
    delegate = Delegate.alloc().init()

    def item(menu, title, action, key="", target=delegate):
        it = menu.addItemWithTitle_action_keyEquivalent_(title, action, key)
        if target is not None:
            it.setTarget_(target)
        return it

    bar = NSMenu.alloc().init()
    top = NSMenuItem.alloc().init()
    bar.addItem_(top)
    menu = NSMenu.alloc().initWithTitle_(NAME)
    item(menu, f"Open {NAME}", "openFiop:", "o")
    item(menu, "Show data folder", "showData:")
    menu.addItem_(NSMenuItem.separatorItem())
    item(menu, f"Quit {NAME}", "terminate:", "q", target=None)
    top.setSubmenu_(menu)
    app.setMainMenu_(bar)

    dock = NSMenu.alloc().init()
    item(dock, f"Open {NAME}", "openFiop:")
    item(dock, "Show data folder", "showData:")
    delegate.dock = dock

    app.setDelegate_(delegate)
    AppHelper.runEventLoop()


# ------------------------------------------------------------- Windows
def run_tray(fiop: Fiop) -> None:
    """An icon by the clock: click to open Fiop, right-click > Quit Fiop."""
    import pystray
    from PIL import Image

    def quit_(icon, item):
        fiop.stop()
        icon.stop()

    icon = pystray.Icon(NAME, Image.open(_resource("desktop/icon-64.png")), NAME, pystray.Menu(
        pystray.MenuItem(f"Open {NAME}", lambda icon, item: fiop.open(), default=True),
        pystray.MenuItem("Show data folder", lambda icon, item: open_folder(fiop.folder)),
        pystray.MenuItem(f"Quit {NAME}", quit_)))

    def setup(icon):
        icon.visible = True
        fiop.start()

    icon.run(setup=setup)


def run_plain(fiop: Fiop) -> None:
    """No icon (Linux, or the icon could not be shown): run until stopped."""
    if fiop.thread is None:
        fiop.start()
    try:
        while fiop.thread.is_alive():
            fiop.thread.join(timeout=1)
    except KeyboardInterrupt:
        fiop.stop()


# ---------------------------------------------------------------- start
def main() -> None:
    if os.name == "posix":
        os.umask(0o077)                 # the data folder and fiop.log are for this user only
    folder = data_dir()
    os.environ["FIOP_DATA_DIR"] = str(folder)
    os.environ["FIOP_DESKTOP"] = "1"
    if sys.platform == "darwin" and not os.environ.get("SSL_CERT_FILE"):
        # The bundled Python looks for web certificates where the build machine
        # kept them; point it at the list that ships with the app instead.
        try:
            import certifi
            os.environ["SSL_CERT_FILE"] = certifi.where()
        except ImportError:
            pass

    if "--mcp" in sys.argv:             # Claude starts this; stdout is its channel
        folder.mkdir(parents=True, exist_ok=True)
        from backend import mcp_server
        mcp_server.main()
        return

    log = _log_to(folder)
    port, running = pick_port()
    if running:
        open_url(f"http://{HOST}:{port}")
        return
    if port is None:
        alert(f"Ports {PORTS.start} to {PORTS.stop - 1} on this computer are all in use, "
              f"so {NAME} has nowhere to run. Restart the computer and open {NAME} again.")
        sys.exit(1)

    fiop = Fiop(port, folder, log)
    try:
        if sys.platform == "darwin" and not os.environ.get("FIOP_NO_ICON"):
            run_mac(fiop)
            return
        if sys.platform == "win32" and not os.environ.get("FIOP_NO_ICON"):
            run_tray(fiop)
            return
    except Exception:
        traceback.print_exc()           # no icon: keep running without one
    run_plain(fiop)


if __name__ == "__main__":
    main()
