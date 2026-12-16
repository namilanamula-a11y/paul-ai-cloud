import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from paul.browser_agent import summarize
from paul.config import Config
from paul.memory import Memory
from paul.planner import Step, builtin_plan
from paul.runner import Runner
from paul.safety import UnsafeURLError, validate_url
from paul.scheduler import cron_matches


class PlannerTests(unittest.TestCase):
    def test_url_command_plans_goto_and_extract(self):
        plan = builtin_plan("Buka https://example.com dan ringkas isinya")
        self.assertEqual([s.action for s in plan.steps], ["goto", "extract_text"])
        self.assertEqual(plan.steps[0].url, "https://example.com")

    def test_links_and_screenshot(self):
        plan = builtin_plan("Ambil tautan dan screenshot dari https://example.com")
        actions = [s.action for s in plan.steps]
        self.assertIn("extract_links", actions)
        self.assertIn("screenshot", actions)

    def test_no_url_is_note(self):
        plan = builtin_plan("halo paul")
        self.assertTrue(all(s.action == "note" for s in plan.steps))

    def test_disallowed_action_rejected(self):
        with self.assertRaises(ValueError):
            Step(action="run_shell").validate()

    def test_dynamic_url_input_wins_over_instruction_url(self):
        plan = builtin_plan("Ringkas halaman ini",
                            url="https://example.org/artikel", mode="ringkas")
        self.assertEqual(plan.url, "https://example.org/artikel")
        self.assertEqual([s.action for s in plan.steps],
                         ["goto", "extract_text"])
        self.assertEqual(plan.steps[0].url, "https://example.org/artikel")

    def test_dynamic_modes(self):
        expected = {
            "tautan": ["goto", "extract_links"],
            "screenshot": ["goto", "screenshot", "extract_text"],
            "lengkap": ["goto", "extract_links", "screenshot", "extract_text"],
        }
        for mode, actions in expected.items():
            plan = builtin_plan("Kerjakan", url="https://example.org", mode=mode)
            self.assertEqual([s.action for s in plan.steps], actions, mode)
            self.assertEqual(plan.mode, mode)

    def test_invalid_mode_rejected(self):
        with self.assertRaises(ValueError):
            builtin_plan("Kerjakan", url="https://example.org", mode="bebas")


class SafetyTests(unittest.TestCase):
    def test_public_https_ok(self):
        self.assertEqual(validate_url("https://example.com"), "https://example.com")

    def test_robots_bom_and_rules(self):
        # Regression: a BOM in robots.txt (Wikipedia) must not corrupt
        # parsing into "disallow everything", and real rules still apply.
        import io
        from unittest import mock
        from paul import safety
        body = b"\xef\xbb\xbfUser-agent: *\nDisallow: /private/\n"

        def fake_response():
            fake = io.BytesIO(body)
            fake.__enter__ = lambda s: s
            fake.__exit__ = lambda s, *a: False
            return fake

        with mock.patch.object(safety.urllib.request, "urlopen",
                               return_value=fake_response()):
            self.assertTrue(safety.robots_allows("https://example.com/page"))
        with mock.patch.object(safety.urllib.request, "urlopen",
                               return_value=fake_response()):
            self.assertFalse(
                safety.robots_allows("https://example.com/private/x"))

    def test_localhost_blocked(self):
        with self.assertRaises(UnsafeURLError):
            validate_url("http://localhost:8000/admin")

    def test_non_http_blocked(self):
        with self.assertRaises(UnsafeURLError):
            validate_url("file:///etc/passwd")


class SchedulerTests(unittest.TestCase):
    def test_daily_cron(self):
        moment = datetime(2026, 12, 16, 1, 0, tzinfo=timezone.utc)
        self.assertTrue(cron_matches("0 1 * * *", moment))
        self.assertFalse(cron_matches("0 2 * * *", moment))

    def test_step_and_range(self):
        moment = datetime(2026, 12, 16, 10, 30, tzinfo=timezone.utc)  # Rabu
        self.assertTrue(cron_matches("*/15 9-17 * * 1-5", moment))


class MemoryAndRunnerTests(unittest.TestCase):
    def test_job_lifecycle_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = Config(data_dir=Path(tmp) / "data",
                            reports_dir=Path(tmp) / "reports")
            outcome = Runner(config).run("Halo PAUL, buat catatan status")
            self.assertEqual(outcome["status"], "completed")
            self.assertTrue(Path(outcome["report_md"]).exists())
            memory = Memory(config.data_dir / "paul.db")
            history = memory.history()
            self.assertEqual(len(history), 1)
            self.assertEqual(history[0]["status"], "completed")

    def test_summarize(self):
        text = "\n".join(["Baris pendek."] +
                         [f"Kalimat panjang nomor {i} yang cukup panjang untuk lolos." for i in range(10)])
        self.assertIn("nomor 0", summarize(text))


class BrowserTests(unittest.TestCase):
    def test_playwright_reads_a_page(self):
        # Local test server: deterministic and offline-safe. In GitHub
        # Actions the same code path opens real public websites.
        try:
            import playwright  # noqa: F401
        except ImportError:
            self.skipTest("playwright belum terinstal")
        import http.server
        import threading

        page = (b"<html><head><title>Halaman Uji PAUL</title></head><body>"
                b"<h1>Halo</h1><p>Ini halaman uji yang cukup panjang untuk "
                b"diringkas oleh PAUL AI Cloud secara otomatis.</p>"
                b"<a href='/lain'>Tautan lain</a></body></html>")

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html")
                self.end_headers()
                self.wfile.write(page)

            def log_message(self, *args):
                pass

        server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/"
            with tempfile.TemporaryDirectory() as tmp:
                config = Config(data_dir=Path(tmp) / "data",
                                reports_dir=Path(tmp) / "reports",
                                respect_robots=False,
                                allow_private_urls=True)  # test server only
                outcome = Runner(config).run(
                    f"Buka {url}, ambil tautan, lalu ringkas isinya")
                self.assertEqual(outcome["status"], "completed", outcome)
                titles = [r.get("title") for r in outcome["results"]]
                self.assertIn("Halaman Uji PAUL", titles)
        finally:
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
