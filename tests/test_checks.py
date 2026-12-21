from http.server import BaseHTTPRequestHandler, HTTPServer
import hashlib
import json
from pathlib import Path
import threading
import unittest
from unittest.mock import Mock

from checks import boot, glance

ROOT = Path(__file__).resolve().parent.parent


def nova(status, console=""):
    return lambda args, **_: Mock(stdout=status if args[1] == "server" else console)


class BootTests(unittest.TestCase):
    def test_marker_on_its_own_line(self):
        self.assertGreaterEqual(boot.verify("id", run=nova("ACTIVE", "x\r\nLAB_DEBIAN_READY\r\n")), 0)

    def test_marker_after_login_prompt(self):
        self.assertTrue(boot.booted("debian13-test login: LAB_DEBIAN_READY\n"))

    def test_active_without_marker_fails(self):
        self.assertFalse(boot.booted("debian13-test login:"))
        self.assertFalse(boot.booted("failed to run: echo LAB_DEBIAN_READY > /dev/console"))
        with self.assertRaises(TimeoutError):
            boot.verify("id", seconds=0.05, run=nova("ACTIVE", "debian13-test login:"))

    def test_nova_error(self):
        with self.assertRaises(RuntimeError):
            boot.verify("id", run=nova("ERROR"))

    def test_terraform_prints_the_same_marker(self):
        self.assertIn(f'printf "\\n{boot.MARKER}\\n"', (ROOT / "tenant/main.tf").read_text())


class FakeGlance(BaseHTTPRequestHandler):
    corrupt = False
    images = {}
    listed = []

    def reply(self, status, body=b""):
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        return self.rfile.read(int(self.headers["Content-Length"]))

    def do_POST(self):
        self.body()
        if self.headers["X-Auth-Token"] != "good":
            return self.reply(401)
        self.images["1"] = b""
        self.reply(201, json.dumps({"id": "1"}).encode())

    def do_PUT(self):
        self.images["1"] = self.body()
        self.reply(204)

    def do_GET(self):
        if self.path.startswith("/v2/images?"):
            first = "marker" not in self.path
            body = {"images": self.listed[:1] if first else self.listed[1:]}
            if first and len(self.listed) > 1:
                body["next"] = "/v2/images?limit=100&marker=1"
            return self.reply(200, json.dumps(body).encode())
        if self.listed:
            content = self.images.get(self.path.split("/")[3])
            return self.reply(404) if content is None else self.reply(200, content)
        self.reply(200, b"broken" if self.corrupt else self.images["1"])

    def do_DELETE(self):
        self.images.clear()
        self.reply(204)

    def log_message(self, *_):
        pass


class GlanceTests(unittest.TestCase):
    def setUp(self):
        FakeGlance.corrupt = False
        FakeGlance.images = {}
        FakeGlance.listed = []
        self.server = HTTPServer(("127.0.0.1", 0), FakeGlance)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.url = f"http://127.0.0.1:{self.server.server_port}"

    def test_round_trip_cleans_up(self):
        glance.verify(self.url, "good", size=1000)
        self.assertEqual(FakeGlance.images, {})

    def test_broken_storage_fails_and_cleans_up(self):
        FakeGlance.corrupt = True
        with self.assertRaisesRegex(RuntimeError, "differs"):
            glance.verify(self.url, "good", size=1000)
        self.assertEqual(FakeGlance.images, {})

    def test_bad_token_fails(self):
        with self.assertRaisesRegex(RuntimeError, "401"):
            glance.verify(self.url, "bad", size=1000)

    def add(self, name, content, stored=True):
        FakeGlance.listed.append({"id": name, "name": name, "status": "active", "os_hash_algo": "sha512",
                                  "os_hash_value": hashlib.sha512(content).hexdigest()})
        if stored:
            FakeGlance.images[name] = content

    def test_all_images_readable_across_pages(self):
        self.add("one", b"1")
        self.add("two", b"2")
        self.assertEqual(glance.verify_all(self.url, "good"), ["one", "two"])

    def test_record_without_file_is_named(self):
        # What a rollback looks like when only the database is shared.
        self.add("old", b"1")
        self.add("new", b"2", stored=False)
        with self.assertRaisesRegex(RuntimeError, r"new \(new\).*404"):
            glance.verify_all(self.url, "good")

    def test_no_images_is_not_a_pass(self):
        with self.assertRaisesRegex(RuntimeError, "no active images"):
            glance.verify_all(self.url, "good")
