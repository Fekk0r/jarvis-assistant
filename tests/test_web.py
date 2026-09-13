"""Tests for core.web -- search parsing, tag stripping, and the
GitHub/gist URL rewriting used by skill acquisition. No network needed."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import web  # noqa: E402


class TestParseSearchHtml(unittest.TestCase):
    def test_extracts_titles_urls_snippets(self):
        page = '''
        <a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fpage">Example Title</a>
        <a class="result__snippet">Some <b>bold</b> snippet &amp; text.</a>
        '''
        results = web.parse_search_html(page, limit=5)
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["title"], "Example Title")
        self.assertEqual(results[0]["url"], "https://example.com/page")
        self.assertIn("bold snippet & text", results[0]["snippet"])

    def test_unwraps_uddg_redirect(self):
        page = '<a class="result__a" href="https://duckduckgo.com/l/?uddg=https%3A%2F%2Fgithub.com%2Fx">X</a>'
        results = web.parse_search_html(page)
        self.assertEqual(results[0]["url"], "https://github.com/x")

    def test_respects_limit(self):
        anchors = "".join(
            f'<a class="result__a" href="https://e.com/{i}">T{i}</a>' for i in range(10)
        )
        self.assertEqual(len(web.parse_search_html(anchors, limit=3)), 3)


class TestStripTags(unittest.TestCase):
    def test_removes_scripts_and_styles(self):
        raw = "<html><head><style>x{}</style></head><body><p>Hello</p>"
        raw += "<script>var a=1;</script> world</body></html>"
        text = web._strip_tags(raw)
        self.assertIn("Hello", text)
        self.assertIn("world", text)
        self.assertNotIn("var a=1", text)

    def test_unescapes_entities(self):
        self.assertIn("&", web._strip_tags("<p>a &amp; b</p>"))


class TestFetchCodeUrl(unittest.TestCase):
    def test_github_blob_rewritten_to_raw(self):
        src = "https://github.com/user/repo/blob/main/plugins/hello.py"
        self.assertEqual(web.rewrite_code_url(src),
                         "https://raw.githubusercontent.com/user/repo/main/plugins/hello.py")

    def test_gist_rewritten_to_raw(self):
        self.assertEqual(web.rewrite_code_url("https://gist.github.com/user/abc123"),
                         "https://gist.github.com/user/abc123/raw")

    def test_plain_url_unchanged(self):
        self.assertEqual(web.rewrite_code_url("https://example.com/x.py"),
                         "https://example.com/x.py")

    def test_non_http_rejected_by_fetch(self):
        self.assertIsNone(web.fetch("file:///etc/passwd"))
        self.assertIsNone(web.fetch("not a url"))


class TestSearchGraceful(unittest.TestCase):
    def test_search_returns_list_when_offline(self):
        # Force requests to fail -> [] rather than an exception.
        import core.web as w
        orig = w.requests
        try:
            w.requests = None
            self.assertEqual(w.search("anything"), [])
            self.assertIsNone(w.fetch("https://example.com"))
        finally:
            w.requests = orig


if __name__ == "__main__":
    unittest.main()
