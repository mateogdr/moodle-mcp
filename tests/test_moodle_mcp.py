"""Tests with invented data: they need neither a Moodle account nor a real key."""
import http.server
import io
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import moodle_mcp as m

SITE, TOKEN = "https://moodle.example.edu/campus", "not-a-real-key"
ENV = {"MOODLE_URL": SITE, "MOODLE_TOKEN": TOKEN}
FILE = SITE + "/webservice/pluginfile.php/1/mod_resource/content/0/Unit%201.pdf"


def call(name, **arguments):
    r = m.handle({"id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}})["result"]
    return r.get("isError", False), r["content"][0]["text"]


class Base(unittest.TestCase):
    def setUp(self):
        p = mock.patch.dict(os.environ, ENV)
        p.start()
        self.addCleanup(p.stop)


class Credentials(Base):
    def test_clean_url(self):
        for given in (SITE, SITE + "/", SITE + "/my/", SITE + "/course/view.php?id=3", SITE + "/login/index.php",
                      "moodle.example.edu/campus"):
            self.assertEqual(m.clean_url(given), SITE)
        self.assertEqual(m.clean_url("https://moodle.example.edu/my"), "https://moodle.example.edu")
        for bad in ("http://moodle.example.edu", "https://user:pass@moodle.example.edu", "", "file:///etc/passwd"):
            with self.assertRaises(m.MoodleError):
                m.clean_url(bad)

    def test_url_and_key_must_come_together(self):
        with mock.patch.dict(os.environ):
            del os.environ["MOODLE_TOKEN"]
            with self.assertRaises(m.MoodleError):
                m.credentials()

    def test_setup_saves_only_a_working_key(self):
        ring = mock.Mock()
        ok = (json.dumps({"sitename": "Demo", "functions": []}).encode(), "")
        bad = (json.dumps({"exception": "x", "errorcode": "invalidtoken"}).encode(), "")
        with mock.patch.object(m, "_keyring", return_value=ring), mock.patch("builtins.input", return_value=SITE), \
                mock.patch("getpass.getpass", return_value=TOKEN), mock.patch("sys.stdout", new=io.StringIO()) as out:
            with mock.patch.object(m, "_post", return_value=bad), self.assertRaises(m.MoodleError):
                m.setup()
            ring.set_password.assert_not_called()
            with mock.patch.object(m, "_post", return_value=ok):
                m.setup()
            ring.set_password.assert_called_once()
            self.assertNotIn(TOKEN, out.getvalue())


class Safety(Base):
    def test_only_allowed_functions(self):
        with mock.patch.object(m, "_post") as post, self.assertRaises(m.MoodleError):
            m.api("mod_assign_save_submission")
        post.assert_not_called()

    def test_key_travels_in_the_body(self):
        with mock.patch.object(m, "_post", return_value=(b"{}", "")) as post:
            m.api("core_webservice_get_site_info")
        url, data = post.call_args[0]
        self.assertNotIn(TOKEN, url)
        self.assertEqual(data["wstoken"], TOKEN)

    def test_redirects_are_not_followed(self):
        seen = []

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append(self.path)
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(302)
                self.send_header("Location", "/elsewhere")
                self.send_header("Content-Length", "0")
                self.end_headers()
            do_GET = do_POST

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with self.assertRaises(m.MoodleError):
            m._post("http://127.0.0.1:%d/start" % server.server_port, {"wstoken": TOKEN})
        self.assertEqual(seen, ["/start"])

    def test_download_rejects_other_addresses(self):
        with mock.patch.object(m, "_post") as post:
            for bad in ("https://evil.example/campus/webservice/pluginfile.php/1/a.pdf",
                        "http://moodle.example.edu/campus/webservice/pluginfile.php/1/a.pdf",
                        "https://moodle.example.edu@evil.example/campus/webservice/pluginfile.php/1/a.pdf",
                        SITE + "/webservice/pluginfile.php/../../login/index.php",
                        SITE + "/webservice/pluginfile.php/%2e%2e/a.pdf", SITE + "/login/index.php"):
                self.assertTrue(call("download_file", url=bad, folder="x")[0], bad)
        post.assert_not_called()

    def test_download_stays_in_its_folder_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, MOODLE_DOWNLOAD_DIR=tmp), \
                mock.patch.object(m, "_post", return_value=(b"data", "application/pdf")):
            first = m.download_file(FILE, "../../outside")["saved_to"]
            second = m.download_file(FILE, "../../outside")["saved_to"]
            self.assertNotEqual(first, second)
            for path in (first, second):
                self.assertEqual(os.path.commonpath([os.path.realpath(tmp), os.path.realpath(path)]),
                                 os.path.realpath(tmp))
            self.assertEqual(os.path.basename(first), "Unit 1.pdf")

    def test_errors_never_show_the_key(self):
        with mock.patch.object(m, "_post", side_effect=ValueError("boom " + TOKEN)):
            failed, text = call("list_courses")
        self.assertTrue(failed)
        self.assertNotIn(TOKEN, text)


class Protocol(Base):
    def test_initialize(self):
        r = m.handle({"id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}})
        self.assertEqual(r["result"]["protocolVersion"], "2024-11-05")
        r = m.handle({"id": 1, "method": "initialize", "params": {"protocolVersion": "1999-01-01"}})
        self.assertIn(r["result"]["protocolVersion"], m.PROTOCOLS)

    def test_tools_list(self):
        tools = m.handle({"id": 1, "method": "tools/list"})["result"]["tools"]
        self.assertEqual([t["name"] for t in tools if not t["annotations"]["readOnlyHint"]], ["download_file"])

    def test_notifications_and_unknown_methods(self):
        self.assertIsNone(m.handle({"method": "notifications/initialized"}))
        self.assertEqual(m.handle({"id": 1, "method": "nope"})["error"]["code"], -32601)
        self.assertTrue(call("nope")[0])

    def test_serve(self):
        lines = 'not json\n{"id": 7, "method": "ping"}\n'
        with mock.patch("sys.stdin", io.StringIO(lines)), mock.patch("sys.stdout", new=io.StringIO()) as out:
            m.serve()
        a, b = map(json.loads, out.getvalue().splitlines())
        self.assertEqual(a["error"]["code"], -32700)
        self.assertEqual(b, {"jsonrpc": "2.0", "id": 7, "result": {}})


class Tools(Base):
    def test_assignments(self):
        data = {"courses": [{"id": 3, "fullname": "Demo", "assignments": [
            {"id": 9, "name": "Lab 1", "duedate": 0, "intro": "<p>Read &amp; solve</p>"}]}]}
        with mock.patch.object(m, "_post", return_value=(json.dumps(data).encode(), "")):
            failed, text = call("assignments", course_id=3)
        self.assertFalse(failed)
        a = json.loads(text)[0]["assignments"][0]
        self.assertEqual((a["description"], a["due"]), ("Read & solve", None))

    def test_plain_drops_scripts(self):
        self.assertEqual(m.plain("<script>x()</script><p>Hi</p><br>there"), "Hi\n\nthere")

    def test_plain_removes_hidden_text(self):
        for bad in ('<span style="display:none">X</span>', "<div STYLE='color:red; Display : None'><p>X</p>X</div>",
                    "<p hidden>X</p>", "<p hidden>X<p>", '<i style="font-size:0px">X</i>', "<b style=opacity:0>X</b>",
                    '<b style="opacity:0.0">X</b>', '<b style="font-size:.0em">X</b>',
                    '<b style="visibility&#58;hidden">X</b>', "<div hidden><div>X</div>X</div>",
                    "<template>X</template>"):
            self.assertEqual(m.plain("a" + bad + "b").replace("\n", ""), "a" + m.HIDDEN + "b", bad)
        self.assertEqual(m.plain("a<!-- X > X -->b" + "".join(chr(0xE0000 + ord(c)) for c in "X")), "ab")

    def test_plain_keeps_visible_text(self):
        for good in ('<span aria-hidden="true">X</span>', '<span title="hidden">X</span>', '<b style="opacity:0.5">X</b>',
                     '<b style="font-size:0.9em">X</b>', '<b style="font-size: small;">X</b>',
                     '<b style="font-size: x-large">X</b>', '<b style="font-size:10px">X</b>',
                     '<b style="font-size:.9em">X</b>', '<b style="opacity:var(--o)">X</b>',
                     '<b style="display:block">X</b>', "<input hidden>X", "<i hidden>&nbsp;\u200b</i>X"):
            self.assertEqual(m.plain(good), "X", good)
        self.assertEqual(m.plain("if a < b and b > c"), "if a < b and b > c")
        self.assertEqual(m.plain(None), "")

    def test_plain_is_fast_with_malformed_pages(self):
        start = time.monotonic()
        for piece in ("<script>", "<style>", "<", "<a", "<!--", "<div>", "</p>", "<div hidden>", "<p><b></i>", "\n ",
                      "<a b='", '<a style="', "&", "<i hidden>x</i>"):
            m.plain(piece * 50000)
            m.plain("<a " + piece.replace(">", "") * 50000 + ">")
        self.assertLess(time.monotonic() - start, 30)

    def test_site_that_is_not_a_web_service(self):
        with mock.patch.object(m, "_post", return_value=(b"<html>", "")):
            self.assertIn("Check the site URL", call("list_courses")[1])


if __name__ == "__main__":
    unittest.main()
