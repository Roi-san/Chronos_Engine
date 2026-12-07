"""
The Yesterday check-in's data (issue 7, 2026-12-07).

`GET /api/yesterday/checkin` always failed with "cannot access free variable
're'": `import re` elsewhere in the dashboard's `do_GET` made `re` a local
name of the whole method, and the check-in's time parser used it before any
assignment in its branch. So the popup never opened by itself (it opens only
with data). This test runs the real handler on a free port, against the test
fixture (the server's ROOT_DIR points at it, and `auto_miss=false` writes
nothing). When it opens by itself is decided in the popup (`hasOpenItems`,
`scripts/regression/checkin_rule_check.mjs`).
"""
import json
import os
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import urlopen

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TESTS_DIR = os.path.join(ROOT_DIR, "tests")
for path in (ROOT_DIR, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

from chronos_fixture import temporary_kairos_user_fixture  # noqa: E402
from test_kairos_v2_direction import _write  # noqa: E402
from utilities.dashboard import server  # noqa: E402


class TheCheckinEndpoint(unittest.TestCase):
    def test_it_answers_with_yesterdays_rows(self):
        from modules.scheduler import schedule_path_for_date
        with temporary_kairos_user_fixture() as fixture:
            _write(schedule_path_for_date("2030-01-01"), {"items": [
                {"name": "Pay rent", "type": "task", "start_time": "14:00", "end_time": "14:30"}]})
            original = server.ROOT_DIR
            server.ROOT_DIR = os.path.dirname(fixture["user_dir"])
            httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.DashboardHandler)
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                port = httpd.server_address[1]
                with urlopen(f"http://127.0.0.1:{port}/api/yesterday/checkin?date=2030-01-01&auto_miss=false", timeout=20) as resp:
                    body = resp.read().decode("utf-8")
            finally:
                httpd.shutdown()
                httpd.server_close()
                server.ROOT_DIR = original
        data = json.loads(body)
        self.assertTrue(data.get("ok"), body[:300])
        names = [row.get("name") for row in data.get("rows") or []]
        self.assertIn("Pay rent", names)


class TrickWait(unittest.TestCase):
    """Found by the same scan (2026-12-07): `import zipfile, time` late in do_POST made
    `time` local to the whole method, so TRICK's WAIT raised UnboundLocalError."""

    def test_wait_answers(self):
        from urllib.request import Request
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.DashboardHandler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            port = httpd.server_address[1]
            body = json.dumps({"command": "WAIT", "target": "widget.timer", "timeout_ms": 50}).encode("utf-8")
            req = Request(f"http://127.0.0.1:{port}/api/trick", data=body, headers={"Content-Type": "application/json"})
            try:
                with urlopen(req, timeout=20) as resp:
                    text = resp.read().decode("utf-8")
            except Exception as exc:  # an HTTP error still carries the body
                text = exc.read().decode("utf-8") if hasattr(exc, "read") else str(exc)
        finally:
            httpd.shutdown()
            httpd.server_close()
        self.assertNotIn("UnboundLocalError", text)
        self.assertNotIn("referenced before assignment", text)
        self.assertNotIn("not associated with a value", text)


if __name__ == "__main__":
    unittest.main()
