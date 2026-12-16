"""Local server: WebSocket frame stream plus the static avatar viewer.

One port serves everything:
- ``GET /``          viewer with controls (drop a .vrm file on it)
- ``GET /overlay``   same viewer, transparent and without UI (for OBS Browser Source)
- ``GET /ws``        WebSocket: JSON frames out, JSON commands in

Bound to 127.0.0.1 by default so nothing is exposed to the network.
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
_ROUTES = {"/": "index.html", "/overlay": "index.html"}


def _static(name: str) -> bytes | None:
    try:
        return resources.files("vtrack.viewer").joinpath(name).read_bytes()
    except (FileNotFoundError, IsADirectoryError):
        return None


class FrameServer:
    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = DEFAULT_PORT,
        on_command: Callable[[dict], None] | None = None,
        avatar: str | Path | None = None,
        hello: Callable[[], dict] | None = None,
    ):
        self.hello = hello
        self.avatar = Path(avatar) if avatar else None
        self.host = host
        self.port = port
        self.on_command = on_command
        self._clients: set[ServerConnection] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._ready = threading.Event()
        self._stop: asyncio.Future | None = None
        self._thread = threading.Thread(target=self._run, name="vtrack-ws", daemon=True)

    # -- lifecycle ------------------------------------------------------------
    def start(self) -> FrameServer:
        self._thread.start()
        self._ready.wait(5)
        return self

    def stop(self) -> None:
        if self._loop and self._stop:
            self._loop.call_soon_threadsafe(self._stop.set_result, None)
        self._thread.join(2)

    @property
    def url(self) -> str:
        return f"http://{self.host}:{self.port}/"

    # -- sending ---------------------------------------------------------------
    def publish(self, frame: Frame) -> None:
        if not self._clients or self._loop is None:
            return
        msg = json.dumps({"type": "frame", **frame.to_dict()}, separators=(",", ":"))
        self._loop.call_soon_threadsafe(broadcast, set(self._clients), msg)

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
    def _http(self, connection: ServerConnection, request: Request) -> Response | None:
        path = request.path.split("?", 1)[0]
        if path == "/ws":
            return None  # continue with the WebSocket handshake
        if path == "/avatar.vrm":
            name = "avatar.vrm"
            body = self.avatar.read_bytes() if self.avatar and self.avatar.is_file() else None
        else:
            name = _ROUTES.get(path, path.lstrip("/"))
            body = _static(name) if name and ".." not in name else None
        if body is None:
            return connection.respond(404, "Not found\n")
        ctype = (
            "model/gltf-binary"
            if name.endswith(".vrm")
            else (mimetypes.guess_type(name)[0] or "application/octet-stream")
        )
        headers = Headers([("Content-Type", ctype), ("Content-Length", str(len(body))), ("Cache-Control", "no-cache")])
        return Response(200, "OK", headers, body)

    async def _handler(self, ws: ServerConnection) -> None:
        self._clients.add(ws)
        try:
            if self.hello:
                await ws.send(json.dumps(self.hello(), separators=(",", ":")))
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
        async with serve(self._handler, self.host, self.port, process_request=self._http):
            self._ready.set()
            await self._stop
