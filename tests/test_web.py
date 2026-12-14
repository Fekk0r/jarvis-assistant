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
        # Force every fetch tier to fail. On CI, the vendored Scrapling
        # dependencies may be installed and could otherwise reach example.com
        # even when the requests fallback is disabled.
        from unittest import mock
        import core.web as w
        with mock.patch.object(w, "requests", None), \
             mock.patch.object(w, "_fetch_stealthy", return_value=None), \
             mock.patch.object(w, "_fetch_dynamic", return_value=None), \
             mock.patch.object(w, "_fetch_scrapling", return_value=None), \
             mock.patch.object(w, "_fetch_jina", return_value=None):
            self.assertEqual(w.search("anything"), [])
            self.assertIsNone(w.fetch("https://example.com"))


class TestAdaptorText(unittest.TestCase):
    def test_prefers_get_all_text(self):
        class Page:
            def get_all_text(self, ignore_tags=None):
                return "all text"
            body = "<p>body</p>"
        self.assertEqual(web._adaptor_text(Page()), "all text")

    def test_falls_back_to_body(self):
        class Page:
            def get_all_text(self, ignore_tags=None):
                raise AttributeError("nope")
            body = "<p>body text</p>"
        self.assertEqual(web._adaptor_text(Page()), "body text")


class TestTieredFetch(unittest.TestCase):
    def test_auto_ladder_uses_strongest_available(self):
        from unittest import mock
        with mock.patch.object(web, "_fetch_stealthy", return_value="stealth text") as stealth, \
             mock.patch.object(web, "_fetch_dynamic") as dynamic, \
             mock.patch.object(web, "_fetch_scrapling") as basic, \
             mock.patch("config.WEB_FETCHER", "auto"):
            self.assertEqual(web.fetch("https://example.com"), "stealth text")
            stealth.assert_called_once()
            dynamic.assert_not_called()
            basic.assert_not_called()

    def test_basic_falls_back_to_requests(self):
        from unittest import mock
        with mock.patch.object(web, "_fetch_scrapling", return_value=None) as basic, \
             mock.patch.object(web, "_fetch_requests", return_value="plain text") as req, \
             mock.patch("config.WEB_FETCHER", "basic"):
            self.assertEqual(web.fetch("https://example.com"), "plain text")
            basic.assert_called_once()
            req.assert_called_once()


class TestCrawl(unittest.TestCase):
    def test_crawl_falls_back_to_fetch_when_crawl4ai_missing(self):
        from unittest import mock
        with mock.patch.object(web, "fetch", return_value="fetched text") as f, \
             mock.patch.object(web, "_fetch_firecrawl", return_value=None):
            self.assertEqual(web.crawl("https://example.com"), "fetched text")
            f.assert_called_once()

    def test_crawl_uses_firecrawl_when_enabled(self):
        from unittest import mock
        with mock.patch.object(web, "_fetch_firecrawl", return_value="# markdown") as fc:
            self.assertEqual(web.crawl("https://example.com"), "# markdown")
            fc.assert_called_once()


class TestJina(unittest.TestCase):
    def test_jina_disabled_returns_none(self):
        from unittest import mock
        with mock.patch("config.WEB_JINA_ENABLED", False):
            self.assertIsNone(web._fetch_jina("https://example.com"))

    def test_jina_reads_markdown(self):
        from unittest import mock
        class FakeResp:
            def __enter__(self):
                return self
            def __exit__(self, *a):
                return False
            def read(self, n):
                return b"# Hello"
        with mock.patch("config.WEB_JINA_ENABLED", True), \
             mock.patch("urllib.request.urlopen", return_value=FakeResp()):
            self.assertEqual(web._fetch_jina("https://example.com"), "# Hello")

    def test_jina_failure_returns_none(self):
        from unittest import mock
        with mock.patch("config.WEB_JINA_ENABLED", True), \
             mock.patch("urllib.request.urlopen", side_effect=Exception("down")):
            self.assertIsNone(web._fetch_jina("https://example.com"))


class TestFirecrawl(unittest.TestCase):
    def test_disabled_returns_none(self):
        from unittest import mock
        with mock.patch("config.FIRECRAWL_ENABLED", False):
            self.assertIsNone(web._fetch_firecrawl("https://example.com"))

    def test_sdk_scrape(self):
        from unittest import mock
        fake_app = mock.Mock()
        fake_app.scrape_url.return_value = {"markdown": "# scraped"}
        fake_sdk = mock.Mock()
        fake_sdk.FirecrawlApp.return_value = fake_app
        with mock.patch("config.FIRECRAWL_ENABLED", True), \
             mock.patch("core.vendor.ensure_firecrawl_sdk"), \
             mock.patch.dict(sys.modules, {"firecrawl": fake_sdk}):
            self.assertEqual(web._fetch_firecrawl("https://example.com"), "# scraped")


if __name__ == "__main__":
    unittest.main()
