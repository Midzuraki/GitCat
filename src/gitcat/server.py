"""Локальный сервер: принимает от хуков терминала (и позже плагина IDE) путь к папке.

Слушает только 127.0.0.1 на случайном порту. Каждый запрос должен нести токен из файла
server.info и правильный заголовок Host, иначе 403 (защита от запросов с веб-страниц).
Принимает только путь, содержимое файлов агент никогда не получает.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from gitcat.core.registry import Registry
from gitcat.paths import info_file

MAX_BODY = 4096
ROUTES = {"/cwd": "terminal", "/ide": "ide_plugin"}


class _Handler(BaseHTTPRequestHandler):
    timeout = 5
    server_version = "gitcat"

    def log_message(self, format, *args):  # noqa: A002 - не засоряем терминал студента
        pass

    def _send(self, code: int, payload: dict | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else b""
        self.send_response(code)
        if body:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _authorized(self) -> bool:
        host = self.headers.get("Host", "").rsplit(":", 1)[0].lower()
        if host not in ("127.0.0.1", "localhost"):
            return False
        token = self.headers.get("X-Gitcat-Token", "")
        return secrets.compare_digest(token.encode(), self.server.token.encode())

    def do_POST(self) -> None:  # noqa: N802
        if not self._authorized():
            return self._send(403, {"error": "forbidden"})
        source = ROUTES.get(urlsplit(self.path).path)
        if source is None:
            return self._send(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self._send(400, {"error": "bad length"})
        if length <= 0:
            return self._send(400, {"error": "empty body"})
        if length > MAX_BODY:
            return self._send(413, {"error": "too large"})

        path = self.rfile.read(length).decode("utf-8", errors="replace").strip()
        root = self.server.registry.update(source, path)
        if root is not None:
            with self.server.hits_lock:
                self.server.hits += 1
        self._send(200, {"repo": str(root) if root else None})

    def do_GET(self) -> None:  # noqa: N802
        if not self._authorized():
            return self._send(403, {"error": "forbidden"})
        if urlsplit(self.path).path != "/active":
            return self._send(404, {"error": "not found"})
        sel = self.server.registry.active()
        self._send(200, {"repo": str(sel.root) if sel else None,
                         "source": sel.source if sel else None})


class _HttpServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address, registry: Registry, token: str):
        super().__init__(address, _Handler)
        self.registry = registry
        self.token = token
        self.hits = 0                      # сколько запросов приняли (для тестов и отладки)
        self.hits_lock = threading.Lock()


class AgentServer:
    def __init__(self, registry: Registry, port: int = 0):
        self.registry = registry
        self.token = secrets.token_urlsafe(16)
        self._httpd = _HttpServer(("127.0.0.1", port), registry, self.token)
        self._thread: threading.Thread | None = None
        self._info_text = ""

    @property
    def port(self) -> int:
        return self._httpd.server_address[1]

    @property
    def hits(self) -> int:
        return self._httpd.hits

    def start(self) -> None:
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        self._write_info()

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()
        self._remove_info()

    def __enter__(self) -> "AgentServer":
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop()

    # файл «порт токен»: хуки читают его при каждом приглашении терминала
    def _write_info(self) -> None:
        path = info_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        self._info_text = f"{self.port} {self.token}\n"
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(self._info_text, encoding="utf-8")
        os.replace(tmp, path)

    def _remove_info(self) -> None:
        path = info_file()
        try:
            if path.read_text(encoding="utf-8") == self._info_text:  # не трогаем чужой запуск
                path.unlink()
        except OSError:
            pass
