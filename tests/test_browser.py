"""Rendered-browser regression tests, using local fixtures and no external assets.

Install the development dependency and browser first:
  python -m pip install playwright==1.62.0
  python -m playwright install chromium
Run from the repository root:
  python -m unittest discover -s tests -v

A missing browser is an error, not a successful skipped test.
"""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest

from playwright.sync_api import sync_playwright


REPO = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
SCRIPT = REPO / "skills" / "japanese-ui-polish" / "scripts" / "inspect-page.js"
COMPARE = SCRIPT.with_name("compare-snapshots.py")
PAGE_STATE = """() => ({
  html: document.documentElement.outerHTML,
  inputs: [...document.querySelectorAll('input,textarea,select')].map(el => ({
    id: el.id, value: el.value, checked: 'checked' in el ? el.checked : null,
    selectedIndex: 'selectedIndex' in el ? el.selectedIndex : null
  })),
  editable: [...document.querySelectorAll('[contenteditable]')].map(el => ({
    id: el.id, html: el.innerHTML
  }))
})"""


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, _format, *_args):
        pass


class BrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = SCRIPT.read_text(encoding="utf-8")
        cls.playwright = sync_playwright().start()
        cls.addClassCleanup(cls.playwright.stop)
        try:
            cls.browser = cls.playwright.chromium.launch(headless=True)
        except Exception as exc:
            raise RuntimeError(
                "Chromiumを起動できません。python -m playwright install chromium を実行してください。"
            ) from exc
        cls.addClassCleanup(cls.browser.close)
        handler = partial(QuietHandler, directory=str(FIXTURES))
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.server_thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.server_thread.start()
        cls.origin = f"http://127.0.0.1:{cls.server.server_port}"

        def stop_server():
            cls.server.shutdown()
            cls.server.server_close()
            cls.server_thread.join(timeout=5)

        cls.addClassCleanup(stop_server)

    def setUp(self):
        self.context = self.browser.new_context(
            viewport={"width": 390, "height": 844},
            device_scale_factor=1,
            service_workers="block",
        )
        self.addCleanup(self.context.close)
        self.external_requests = []

        def local_only(route):
            if route.request.url.startswith(self.origin + "/"):
                route.continue_()
            else:
                self.external_requests.append(route.request.url)
                route.abort()

        self.context.route("**/*", local_only)
        self.page = self.context.new_page()

    def open_fixture(self, filename):
        self.page.goto(self.origin + "/" + filename, wait_until="networkidle")
        self.page.evaluate("() => document.fonts.ready.then(() => document.fonts.status)")
        self.assertEqual(self.external_requests, [], "A fixture requested an external resource")

    def inspect(self):
        # Every inspection must leave the actual DOM and current input values intact.
        before = self.page.evaluate(PAGE_STATE)
        requests = []

        def record_request(request):
            requests.append(request.url)

        self.page.on("request", record_request)
        try:
            report = self.page.evaluate(self.source)
            self.page.wait_for_timeout(50)
        finally:
            self.page.remove_listener("request", record_request)
        after = self.page.evaluate(PAGE_STATE)
        self.assertEqual(before, after, "The inspector changed the DOM or an input value")
        self.assertEqual(requests, [], "The inspector caused a network request")
        self.assertEqual(self.external_requests, [], "The inspector attempted an external request")
        self.assertEqual(report["schema"], "japanese-ui-polish/1")
        return report

    def test_external_and_inline_css_produce_same_rendered_findings(self):
        self.open_fixture("inline.html")
        inline = self.inspect()
        inline_color = self.page.locator(".brand").evaluate("el => getComputedStyle(el).backgroundColor")
        self.open_fixture("external.html")
        external = self.inspect()
        external_color = self.page.locator(".brand").evaluate("el => getComputedStyle(el).backgroundColor")
        self.assertEqual(inline_color, "rgb(109, 40, 217)")
        self.assertEqual(external_color, inline_color)
        self.assertEqual(inline["findings"], external["findings"])
        self.assertEqual(inline["snapshot"], external["snapshot"])

    def test_equivalent_line_height_units_have_consistent_wrap_evidence(self):
        self.open_fixture("wrap.html")
        report = self.inspect()
        wrapping = {
            item["selector"]: item["evidence"] for item in report["findings"]
            if item["rule"] == "short-final-line"
        }
        self.assertEqual(set(wrapping), {"#unitless", "#em", "#percent"})
        reference = wrapping["#unitless"]
        self.assertGreaterEqual(len(reference["lines"]), 2, "Fixture must actually wrap")
        self.assertLessEqual(reference["lastLineCharacters"], 3)
        self.assertEqual(reference["lineHeight"], "24px")
        for selector in ("#em", "#percent"):
            self.assertEqual(wrapping[selector]["lines"], reference["lines"])
            self.assertEqual(wrapping[selector]["lineHeight"], reference["lineHeight"])
            self.assertEqual(wrapping[selector]["lastLineCharacters"], reference["lastLineCharacters"])

    def test_deliberate_br_is_not_reported_as_accidental_wrap(self):
        self.open_fixture("wrap.html")
        report = self.inspect()
        self.assertFalse(any(
            item["selector"] == "#intentional" and item["rule"] == "short-final-line"
            for item in report["findings"]
        ))
        self.assertGreaterEqual(report["coverage"]["explicitBreaksSkipped"], 1)

    def test_price_claims_and_purple_brand_are_preserved_without_taste_flags(self):
        self.open_fixture("external.html")
        report = self.inspect()
        for text in ("ふじた工房", "3,980円（税込）", "累計1,000件以上", "満足度98%"):
            self.assertIn(text, report["snapshot"]["text"])
        self.assertEqual(report["findings"], [], "A healthy fixture should not be penalized for its brand or claims")

    def test_missing_label_overflow_and_clipping_are_found(self):
        self.open_fixture("issues.html")
        report = self.inspect()
        rules = {(item["rule"], item["selector"]) for item in report["findings"]}
        self.assertTrue(any(rule == "page-horizontal-overflow" for rule, _ in rules))
        self.assertIn(("clipped-short-text", "#clipped"), rules)
        self.assertIn(("input-label-review", "#unlabeled"), rules)
        self.assertNotIn(("input-label-review", "#named"), rules)

    def test_native_semantic_label_has_no_false_missing_label_report(self):
        self.open_fixture("external.html")
        report = self.inspect()
        self.assertFalse(any(item["rule"] == "input-label-review" for item in report["findings"]))
        email = next(control for form in report["snapshot"]["forms"] for control in form["controls"]
                     if control["name"] == "email")
        self.assertEqual(email["label"], "メールアドレス")

    def test_input_textarea_editable_and_hidden_values_are_excluded(self):
        self.open_fixture("privacy.html")
        self.page.locator("#memo").fill("PRIVATE_TEXTAREA_RUNTIME")
        self.page.locator("#name").fill("PRIVATE_INPUT_RUNTIME")
        report = self.inspect()
        encoded = json.dumps(report, ensure_ascii=False)
        markers = (
            "PRIVATE_INPUT_MARKER", "PRIVATE_INPUT_RUNTIME", "PRIVATE_PASSWORD_MARKER",
            "PRIVATE_TEXTAREA_SOURCE", "PRIVATE_TEXTAREA_RUNTIME", "PRIVATE_OPTION_MARKER",
            "PRIVATE_EDITABLE_MARKER", "PRIVATE_NESTED_MARKER", "PRIVATE_HIDDEN_MARKER",
            "PRIVATE_OPACITY_MARKER",
        )
        for marker in markers:
            self.assertNotIn(marker, encoded)
        self.assertIn("公開説明文", report["snapshot"]["text"])
        self.assertIn("表示名", report["snapshot"]["text"])

    def test_query_and_hash_are_part_of_snapshot_page_identity(self):
        self.open_fixture("external.html?campaign=local#pricing")
        report = self.inspect()
        self.assertEqual(report["page"]["path"], "/external.html?campaign=local#pricing")

    def test_display_contents_preserves_rendered_price_and_anchor(self):
        self.open_fixture("external.html")
        self.page.locator("main").evaluate("""main => {
            main.insertAdjacentHTML('beforeend',
                '<p id="contents-price" style="display:contents">月額3,980円</p>' +
                '<a href="/contents" style="display:contents"><span>予約する</span></a>');
        }""")
        report = self.inspect()
        self.assertIn("月額3,980円", report["snapshot"]["text"])
        self.assertIn({"href": "/contents", "text": "予約する"}, report["snapshot"]["links"])

    def test_rendered_snapshots_report_lost_fee_and_changed_form(self):
        self.open_fixture("external.html")
        before = self.inspect()
        self.page.evaluate("""() => {
            document.querySelector('#price').remove();
            document.querySelector('#email').required = false;
        }""")
        after = self.inspect()
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            old_path, new_path, protected_path = (folder / name for name in ("before.json", "after.json", "protected.json"))
            old_path.write_text(json.dumps(before, ensure_ascii=False), encoding="utf-8")
            new_path.write_text(json.dumps(after, ensure_ascii=False), encoding="utf-8")
            protected_path.write_text(json.dumps(["3,980円（税込）", "満足度98%"], ensure_ascii=False), encoding="utf-8")
            run = subprocess.run([
                sys.executable, str(COMPARE), str(old_path), str(new_path),
                "--protect", str(protected_path), "--json",
            ], text=True, encoding="utf-8", capture_output=True, timeout=10)
        self.assertEqual(run.returncode, 0, run.stderr)
        comparison = json.loads(run.stdout)
        self.assertEqual(comparison["protected_text"]["missing"], ["3,980円（税込）"])
        self.assertIn("満足度98%", comparison["protected_text"]["retained"])
        self.assertEqual(len(comparison["review"]["forms_removed"]), 1)
        self.assertEqual(len(comparison["review"]["forms_added"]), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
