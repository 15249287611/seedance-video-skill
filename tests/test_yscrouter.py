"""Runs the script against a local stand-in for the API. Nothing is charged.

    python3 -m unittest discover -s tests
"""
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "skills", "seedance-video", "scripts", "yscrouter.py")
PRICES = {"models": {
    "seedance-2.6-flash": {"kind": "video", "unit": "second", "title": "Seedance 2.6 Flash", "seconds": [4, 30], "ratios": ["16:9", "9:16"], "refs": [10, 5, 5], "ref_video_billed": True, "tiers": {"720p": 0.025, "1080p": 0.05}},
    "deal": {"kind": "video", "unit": "video", "title": "Deal", "seconds": [4, 30], "ratios": ["16:9"], "refs": [30, 0, 10], "ref_video_billed": False, "tiers": {"720p": 0.9}},
    "banana-pro": {"kind": "image", "unit": "image", "title": "Nano Banana Pro", "refs": 2, "tiers": {"1K": 0.05}},
}}
KEY = "sk-test-only-secret"


class Api(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body, kind="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        s = self.server
        s.posts.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"]))), self.headers.get("Authorization")))
        code, body = s.post_reply
        self.reply(code, body)

    def do_GET(self):
        s = self.server
        s.gets.append((self.path, self.headers.get("Authorization")))
        if self.path == "/guide/prices.json":
            return self.reply(*s.prices)
        if self.path.startswith("/file/"):
            return self.reply(200, b"MEDIA", "video/mp4")
        if self.path.startswith("/yscrouter/v1/tasks/"):
            return self.reply(*(s.tasks.pop(0) if len(s.tasks) > 1 else s.tasks[0]))
        self.reply(404, {"error": {"message": "not found"}})


class Case(unittest.TestCase):
    def setUp(self):
        self.s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api)
        self.base = "http://127.0.0.1:%d" % self.s.server_port
        self.s.posts, self.s.gets, self.s.prices = [], [], (200, PRICES)
        self.s.post_reply = (200, {"id": "task_1", "status": "queued"})
        self.s.tasks = [(200, {"status": "in_progress", "progress": 40}), (200, {"status": "completed", "progress": 100, "url": self.base + "/file/a.mp4"})]
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.s.shutdown()
        self.s.server_close()
        self.tmp.cleanup()

    def run_it(self, *args, **env):
        e = {**os.environ, "YSCROUTER_BASE_URL": self.base, "YSCROUTER_API_KEY": KEY, "YSCROUTER_POLL_SECONDS": "0.05", **env}
        r = subprocess.run([sys.executable, os.path.abspath(SCRIPT), *args], cwd=self.tmp.name, env=e, capture_output=True, text=True, timeout=60)
        self.assertNotIn(KEY, r.stdout + r.stderr)
        return r

    def path(self, name, data=b"x"):
        p = os.path.join(self.tmp.name, name)
        with open(p, "wb") as f:
            f.write(data)
        return p

    def test_price_only_by_default(self):
        r = self.run_it("video", "cat")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("$0.125", r.stdout)
        self.assertEqual(self.s.posts, [])

    def test_price_needs_no_key(self):
        self.assertEqual(self.run_it("video", "cat", YSCROUTER_API_KEY="").returncode, 0)
        r = self.run_it("video", "cat", "--yes", YSCROUTER_API_KEY="")
        self.assertEqual((r.returncode, self.s.posts), (2, []))
        self.assertIn("YSCROUTER_API_KEY is not set", r.stderr)

    def test_generate_and_save(self):
        r = self.run_it("video", "cat", "--yes", "--ratio", "9:16", "--no-audio")
        self.assertEqual(r.returncode, 0, r.stderr)
        path, body, auth = self.s.posts[0]
        self.assertEqual((path, auth, len(self.s.posts)), ("/v1/videos", "Bearer " + KEY, 1))
        self.assertEqual(body, {"model": "seedance-2.6-flash", "prompt": "cat", "seconds": 5, "resolution": "720p", "aspect_ratio": "9:16", "generate_audio": False})
        with open(os.path.join(self.tmp.name, "video.mp4"), "rb") as f:
            self.assertEqual(f.read(), b"MEDIA")
        self.assertEqual([a for p, a in self.s.gets if p.startswith("/file/")], [None])

    def test_never_overwrites(self):
        self.path("video.mp4", b"mine")
        self.assertIn("video-2.mp4", self.run_it("wait", "task_1").stdout)
        with open(os.path.join(self.tmp.name, "video.mp4"), "rb") as f:
            self.assertEqual(f.read(), b"mine")

    def test_max_cost(self):
        r = self.run_it("video", "cat", "--yes", "--max-cost", "0.1")
        self.assertEqual((r.returncode, self.s.posts), (2, []))
        self.assertEqual(self.run_it("video", "cat", "--yes", "--max-cost", "0.125").returncode, 0)

    def test_reference_video_counts_toward_the_limit(self):
        r = self.run_it("video", "cat", "--ref-video", "https://e.com/a.mp4", "--yes", "--max-cost", "0.5")
        self.assertEqual((r.returncode, self.s.posts), (2, []))
        self.assertIn("$0.875", r.stdout)

    def test_flat_price(self):
        self.assertIn("$0.9", self.run_it("video", "cat", "--model", "deal", "--seconds", "30").stdout)

    def test_local_files_become_data_urls(self):
        self.path("a.png", b"img")
        self.run_it("video", "cat", "--yes", "--first", "a.png", "--last", "https://e.com/b.png")
        body = self.s.posts[0][1]
        self.assertEqual((body["input_reference"], body["last_frame"]), ("data:image/png;base64,aW1n", "https://e.com/b.png"))

    def test_bad_input_is_caught_before_submitting(self):
        self.path("a.txt")
        for args in (["--seconds", "3"], ["--resolution", "4k"], ["--ratio", "2:1"], ["--model", "nope"], ["--model", "banana-pro"], ["--last", "https://e.com/b.png"],
                     ["--first", "https://e.com/a.png", "--ref-image", "https://e.com/b.png"], ["--first", "a.txt"], ["--first", "missing.png"], ["--model", "deal", "--ref-video", "https://e.com/a.mp4"]):
            r = self.run_it("video", "cat", "--yes", *args)
            self.assertEqual((r.returncode, self.s.posts), (2, []), args)

    def test_failed_task(self):
        self.s.tasks = [(200, {"status": "failed", "progress": 100, "error": {"message": "blocked"}})]
        r = self.run_it("video", "cat", "--yes")
        self.assertEqual(r.returncode, 1)
        self.assertIn("failed, not charged: blocked", r.stderr)

    def test_still_running(self):
        self.s.tasks = [(200, {"status": "queued", "progress": 0})]
        r = self.run_it("video", "cat", "--yes", "--wait", "1")
        self.assertEqual(r.returncode, 3)
        self.assertIn("wait task_1", r.stderr)

    def test_reading_survives_errors(self):
        self.s.tasks = [(502, {}), (429, {}), (200, {"status": "completed", "url": self.base + "/file/a.mp4"})]
        self.assertEqual(self.run_it("wait", "task_1").returncode, 0)

    def test_submission_is_never_repeated(self):
        for reply, code in (((502, {}), 4), ((200, {}), 4), ((403, {"error": {"message": "no balance"}}), 1)):
            self.s.posts, self.s.post_reply = [], reply
            r = self.run_it("video", "cat", "--yes")
            self.assertEqual((r.returncode, len(self.s.posts)), (code, 1), reply)
        self.assertIn("no balance", r.stderr)

    def test_no_price_list_no_submission(self):
        self.s.prices = (500, {})
        r = self.run_it("video", "cat", "--yes")
        self.assertEqual((r.returncode, self.s.posts), (1, []))

    def test_images(self):
        self.s.tasks = [(200, {"status": "completed", "data": [{"url": self.base + "/file/1.png"}, {"url": self.base + "/file/2.png"}]})]
        r = self.run_it("image", "cat", "--yes", "--n", "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.s.posts[0][:2], ("/yscrouter/v1/images", {"model": "banana-pro", "prompt": "cat", "size": "1K", "n": 2}))
        self.assertEqual(sorted(os.listdir(self.tmp.name)), ["image-2.png", "image.png"])

    def test_plain_http_is_refused(self):
        self.assertEqual(self.run_it("models", YSCROUTER_BASE_URL="http://example.com").returncode, 2)

    def test_models(self):
        out = self.run_it("models", "--kind", "video").stdout
        self.assertIn("seedance-2.6-flash", out)
        self.assertNotIn("banana-pro", out)


if __name__ == "__main__":
    unittest.main()
