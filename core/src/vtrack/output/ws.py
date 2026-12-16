"""Local server: WebSocket stream, overlay page, and the files the app needs.

One port serves everything:
- ``GET /``, ``/overlay``  avatar view (``/overlay`` is transparent, for OBS)
- ``GET /ws``              WebSocket: JSON frames and state out, JSON commands in
- files registered with ``set_file`` (the avatar, PNG-tuber layers) and
  dynamic routes registered with ``set_dynamic`` (the debug image)

Bound to 127.0.0.1. Browsers allow any web page to talk to localhost, so the
WebSocket and CORS only accept our own origins (the overlay page itself, the
Tauri app, the Vite dev server); a random site open in the browser can
neither send commands nor read files.
"""

from __future__ import annotations

import asyncio
import json
import mimetypes
import threading
from collections.abc import Callable
from importlib import resources
from pathlib import Path

from websockets.asyncio.server import ServerConnection, broadcast, serve
from websockets.datastructures import Headers
from websockets.http11 import Request, Response

from ..frame import Frame

DEFAULT_PORT = 39540

# Origins of the desktop app (Tauri on macOS/Linux and Windows) and of the
# UI dev server. The server's own pages are added at start-up.
APP_ORIGINS = (
    "tauri://localhost",
    "http://tauri.localhost",
    "https://tauri.localhost",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def _static(name: str) -> bytes | None:
    if not name or ".." in name or name.startswith("/"):
        return None
    try:
        return resources.files("vtrack.viewer").joinpath(name).read_bytes()
    except (FileNotFoundError, IsADirectoryError, OSError):
        return None


def _page(name: str) -> bytes | None:
    """A built page (overlay.html from app/ui) if present, else the bundled viewer."""
    return _static(name) or _static("index.html")


class FrameServer:
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = DEFAULT_PORT,
        on_command: Callable[[dict], None] | None = None,
        avatar: str | Path | None = None,
        hello: Callable[[], dict | list[dict]] | None = None,
        extra_origins: tuple[str, ...] = (),
    ):
        self.hello = hello
        self.host = host
        self.port = port
        self.on_command = on_command
        self.extra_origins = extra_origins
        self._files: dict[str, Path] = {}
        self._dynamic: dict[str, Callable[[], tuple[bytes, str] | None]] = {}
        if avatar:
            self.set_file("/avatar.vrm", avatar)
        self._clients: set[ServerConnection] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._ready = threading.Event()
        self._stop: asyncio.Future | None = None
        self._thread = threading.Thread(target=self._run, name="vtrack-ws", daemon=True)

    # -- lifecycle ------------------------------------------------------------
    def start(self) -> FrameServer:
        self._thread.start()
        if not self._ready.wait(5):
            raise RuntimeError(f"server did not start on {self.host}:{self.port}")
        return self

    def stop(self) -> None:
        if self._loop and self._stop and not self._stop.done():
            self._loop.call_soon_threadsafe(self._stop.set_result, None)
        self._thread.join(2)

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}/"

    @property
    def origins(self) -> set[str]:
        own = {f"http://{h}:{self.port}" for h in ("127.0.0.1", "localhost", self.host)}
        return own | set(APP_ORIGINS) | set(self.extra_origins)

    # -- routes ------------------------------------------------------------------
    def set_file(self, route: str, path: str | Path | None) -> None:
        if path is None:
            self._files.pop(route, None)
        else:
            self._files[route] = Path(path)

    def set_dynamic(self, route: str, fn: Callable[[], tuple[bytes, str] | None]) -> None:
        self._dynamic[route] = fn

    # -- sending ---------------------------------------------------------------
    def publish(self, frame: Frame) -> None:
        self.broadcast({"type": "frame", **frame.to_dict()})

    def broadcast(self, message: dict) -> None:
        """Send a JSON message to every connected client (thread-safe)."""
        if not self._clients or self._loop is None:
            return
        msg = json.dumps(message, separators=(",", ":"))
        self._loop.call_soon_threadsafe(broadcast, set(self._clients), msg)

    @property
    def client_count(self) -> int:
        return len(self._clients)

    # -- internals ---------------------------------------------------------------
    def _cors(self, request: Request) -> list[tuple[str, str]]:
        origin = request.headers.get("Origin")
        if origin and origin in self.origins:
            return [("Access-Control-Allow-Origin", origin), ("Vary", "Origin")]
        return []

    def _http(self, connection: ServerConnection, request: Request) -> Response | None:
        path = request.path.split("?", 1)[0]
        if path == "/ws":
            origin = request.headers.get("Origin")
            if origin is not None and origin not in self.origins:
                return connection.respond(403, "Origin not allowed\n")
            return None  # continue with the WebSocket handshake
        body: bytes | None = None
        ctype = None
        if path in self._files:
            f = self._files[path]
            body = f.read_bytes() if f.is_file() else None
        elif path in self._dynamic:
            res = self._dynamic[path]()
            if res is not None:
                body, ctype = res
        elif path in ("/", "/overlay"):
            body, ctype = _page("overlay.html"), "text/html"
        else:
            body = _static(path.lstrip("/"))
        if body is None:
            return connection.respond(404, "Not found\n")
        if ctype is None:
            ctype = "model/gltf-binary" if path.endswith(".vrm") else mimetypes.guess_type(path)[0]
        headers = Headers(
            [
                ("Content-Type", ctype or "application/octet-stream"),
                ("Content-Length", str(len(body))),
                ("Cache-Control", "no-cache"),
                *self._cors(request),
            ]
        )
        return Response(200, "OK", headers, body)

    async def _handler(self, ws: ServerConnection) -> None:
        self._clients.add(ws)
        try:
            if self.hello:
                hello = self.hello()
                for msg in hello if isinstance(hello, list) else [hello]:
                    await ws.send(json.dumps(msg, separators=(",", ":")))
            async for raw in ws:
                try:
                    cmd = json.loads(raw)
                except (TypeError, ValueError):
                    continue
                if self.on_command and isinstance(cmd, dict):
                    self.on_command(cmd)
        finally:
            self._clients.discard(ws)

    def _run(self) -> None:
        asyncio.run(self._main())

    async def _main(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._stop = self._loop.create_future()
        async with serve(self._handler, self.host, self.port, process_request=self._http) as srv:
            # With port 0 the OS picks a free port; report the real one.
            self.port = srv.sockets[0].getsockname()[1]
            self._ready.set()
            await self._stop
