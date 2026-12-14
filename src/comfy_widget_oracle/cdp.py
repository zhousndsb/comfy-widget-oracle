"""A minimal Chrome DevTools Protocol client, just enough to drive a local ComfyUI page.

No Selenium, no Playwright: one websocket, one Runtime.evaluate helper, and the browser is
started headless with a throwaway profile so nothing of the user's is touched.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websocket

# What the page must have before we can ask it anything.
READY_JS = (
    "typeof app !== 'undefined' && !!app.graph && "
    "typeof app.graphToPrompt === 'function' && typeof app.loadGraphData === 'function'"
)

CANDIDATES: tuple[str, ...] = (
    os.environ.get("COMFTY_ORACLE_BROWSER", ""),
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
)


def find_browser(explicit: str | None = None) -> str:
    for candidate in (explicit, *CANDIDATES):
        if candidate and Path(candidate).is_file():
            return candidate
    raise RuntimeError("No Chromium-based browser found. Set COMFTY_ORACLE_BROWSER to its executable.")


class CDP:
    """One page target, one websocket."""

    def __init__(self, ws_url: str, timeout: float = 180.0) -> None:
        self.ws = websocket.create_connection(ws_url, timeout=timeout, max_size=256 * 1024 * 1024)
        self._id = 0

    def send(self, method: str, **params: object) -> dict:
        self._id += 1
        mid = self._id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    def evaluate(self, expression: str, await_promise: bool = False) -> object:
        result = self.send(
            "Runtime.evaluate",
            expression=expression,
            returnByValue=True,
            awaitPromise=await_promise,
        )
        if "exceptionDetails" in result:
            raise RuntimeError(str(result["exceptionDetails"])[:2000])
        return result.get("result", {}).get("value")

    def close(self) -> None:
        try:
            self.ws.close()
        except Exception:  # noqa: BLE001
            pass


class Browser:
    """A headless Chromium parked on the ComfyUI page, ready for graphToPrompt()."""

    def __init__(
        self,
        comfy_url: str = "http://127.0.0.1:8188",
        browser_path: str | None = None,
        port: int = 9222,
        ready_timeout: float = 120.0,
    ) -> None:
        self.comfy_url = comfy_url.rstrip("/")
        self.browser_path = find_browser(browser_path)
        self.port = port
        self.ready_timeout = ready_timeout
        self.proc: subprocess.Popen[bytes] | None = None
        self.profile: str | None = None
        self.cdp: CDP | None = None

    def __enter__(self) -> Browser:
        self.profile = tempfile.mkdtemp(prefix="comfy-oracle-")
        self.proc = subprocess.Popen(
            [
                self.browser_path,
                f"--remote-debugging-port={self.port}",
                "--headless=new",
                "--no-first-run",
                "--no-default-browser-check",
                f"--user-data-dir={self.profile}",
                "about:blank",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            page = self._wait_for_page()
            self.cdp = CDP(page["webSocketDebuggerUrl"])
            self.cdp.send("Page.enable")
            self.cdp.send("Runtime.enable")
            self.cdp.send("Page.navigate", url=self.comfy_url)
            self._wait_for_frontend()
        except Exception:
            self.__exit__(None, None, None)
            raise
        return self

    def _wait_for_page(self) -> dict:
        deadline = time.time() + 30
        while time.time() < deadline:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/json/list", timeout=2) as fh:
                    targets = json.load(fh)
                for target in targets:
                    if target.get("type") == "page":
                        return target
            except Exception:  # noqa: BLE001
                time.sleep(0.3)
        raise RuntimeError("DevTools endpoint never came up")

    def _wait_for_frontend(self) -> None:
        assert self.cdp is not None
        deadline = time.time() + self.ready_timeout
        while time.time() < deadline:
            time.sleep(0.4)
            try:
                if self.cdp.evaluate(READY_JS):
                    return
            except Exception:  # noqa: BLE001
                pass
        raise RuntimeError("ComfyUI frontend never became ready")

    def eval(self, expression: str, await_promise: bool = False) -> object:
        assert self.cdp is not None
        return self.cdp.evaluate(expression, await_promise)

    def __exit__(self, *exc: object) -> None:
        if self.cdp is not None:
            self.cdp.close()
            self.cdp = None
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=8)
            except Exception:  # noqa: BLE001
                self.proc.kill()
            self.proc = None
        if self.profile is not None:
            time.sleep(0.3)
            shutil.rmtree(self.profile, ignore_errors=True)
            self.profile = None


def eprint(*args: object) -> None:
    print(*args, file=sys.stderr)
