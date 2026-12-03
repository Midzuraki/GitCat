import http.client
import json
import os
import time

from gitcat.core.registry import Registry
from gitcat.paths import info_file
from gitcat.server import MAX_BODY, AgentServer
from tests.helpers import GitTestCase


def wait_for(cond, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.05)
    return False


class ServerTests(GitTestCase):
    def setUp(self):
        super().setUp()
        os.environ["GITCAT_HOME"] = str(self.tmp / "data")   # откатится вместе с остальным окружением
        self.registry = Registry()
        self.server = AgentServer(self.registry)
        self.server.start()
        self.addCleanup(self.server.stop)

    def request(self, method, path, body=b"", token="default", host=None):
        headers = {}
        if token == "default":
            token = self.server.token
        if token is not None:
            headers["X-Gitcat-Token"] = token
        if host is not None:
            headers["Host"] = host
        conn = http.client.HTTPConnection("127.0.0.1", self.server.port, timeout=5)
        try:
            conn.request(method, path, body=body, headers=headers)
            resp = conn.getresponse()
            raw = resp.read()
            return resp.status, (json.loads(raw) if raw else None)
        finally:
            conn.close()

    def test_cwd_updates_registry(self):
        repo = self.make_repo()
        status, data = self.request("POST", "/cwd", str(repo).encode("utf-8"))
        self.assertEqual(status, 200)
        self.assertEqual(self.registry.active().root.resolve(), repo.resolve())
        self.assertEqual(self.server.hits, 1)
        status, data = self.request("GET", "/active")
        self.assertEqual((status, data["source"]), (200, "terminal"))

    def test_non_ascii_path(self):
        repo = self.make_repo("проект лаба")
        self.assertEqual(self.request("POST", "/cwd", str(repo).encode("utf-8"))[0], 200)
        self.assertEqual(self.registry.active().root.resolve(), repo.resolve())

    def test_non_repo_is_accepted_but_ignored(self):
        plain = self.tmp / "plain"
        plain.mkdir()
        status, data = self.request("POST", "/cwd", str(plain).encode())
        self.assertEqual((status, data["repo"]), (200, None))
        self.assertIsNone(self.registry.active())
        self.assertEqual(self.server.hits, 0)

    def test_ide_route_has_higher_priority(self):
        a, b = self.make_repo("a"), self.make_repo("b")
        self.request("POST", "/ide", str(a).encode())
        self.request("POST", "/cwd", str(b).encode())
        self.assertEqual(self.registry.active().source, "ide_plugin")

    def test_wrong_or_missing_token_is_forbidden(self):
        repo = str(self.make_repo()).encode()
        self.assertEqual(self.request("POST", "/cwd", repo, token="wrong")[0], 403)
        self.assertEqual(self.request("POST", "/cwd", repo, token=None)[0], 403)
        self.assertEqual(self.request("GET", "/active", token=None)[0], 403)
        self.assertIsNone(self.registry.active())

    def test_foreign_host_header_is_forbidden(self):
        # защита от DNS rebinding: запрос «с чужого сайта» приходит с чужим Host
        repo = str(self.make_repo()).encode()
        self.assertEqual(self.request("POST", "/cwd", repo, host="evil.example.com")[0], 403)
        self.assertIsNone(self.registry.active())

    def test_bad_requests(self):
        self.assertEqual(self.request("POST", "/cwd", b"")[0], 400)
        self.assertEqual(self.request("POST", "/nope", b"x")[0], 404)
        self.assertEqual(self.request("POST", "/cwd", b"x" * (MAX_BODY + 1))[0], 413)

    def test_info_file_lifecycle(self):
        text = info_file().read_text(encoding="utf-8")
        self.assertEqual(text, f"{self.server.port} {self.server.token}\n")
        self.server.stop()
        self.assertFalse(info_file().exists())

    def test_stop_keeps_info_of_a_newer_agent(self):
        info_file().write_text("1 other-agent\n", encoding="utf-8")
        self.server.stop()
        self.assertTrue(info_file().exists())
