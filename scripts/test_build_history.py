#!/usr/bin/env python3
"""Unit tests for scripts/build_history.py classification and link mapping."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_history as bh


class ClassifyTests(unittest.TestCase):
    def test_post_for_new_blog_page(self):
        changes = [("A", "blog/new-post/index.html")]
        self.assertEqual(bh.classify("Publish article", changes, False), "Post")

    def test_fixed(self):
        self.assertEqual(bh.classify("Fix GSC issues (#56)", [], False), "Fixed")
        self.assertEqual(bh.classify("Correct title entity", [], False), "Fixed")

    def test_added_page(self):
        changes = [("A", "faq/index.html")]
        self.assertEqual(bh.classify("Publish reviewed pages", changes, False), "Added")

    def test_merge(self):
        self.assertEqual(
            bh.classify("Merge pull request #42 from x", [], True), "Merge")

    def test_changed_default(self):
        self.assertEqual(
            bh.classify("Refresh snapshot from GitHub", [], False), "Changed")


class LiveUrlTests(unittest.TestCase):
    def test_directory_page(self):
        existing = {"faq/index.html", "index.html"}
        self.assertEqual(
            bh.live_url_for("faq/index.html", existing),
            "https://michaelpgoodman.com/faq/")

    def test_homepage(self):
        self.assertEqual(
            bh.live_url_for("index.html", {"index.html"}),
            "https://michaelpgoodman.com/")

    def test_deleted_page_has_no_live_url(self):
        self.assertIsNone(bh.live_url_for("gone/index.html", {"index.html"}))

    def test_non_page_file(self):
        self.assertIsNone(bh.live_url_for("scripts/x.py", {"index.html"}))


class RenderTests(unittest.TestCase):
    def test_entry_escapes_html(self):
        entry = {
            "date": "2026-12-17", "type": "Fixed",
            "title": "Fix <script>alert(1)</script>",
            "url": "https://example.com/", "live_url": None,
            "pr": 1, "pr_url": "https://github.com/x/pull/1",
            "commit": "a" * 40, "commit_url": "https://github.com/x/commit/a",
            "files_changed": 2,
        }
        rendered = bh.render_entry(entry)
        self.assertNotIn("<script>alert", rendered)
        self.assertIn("&lt;script&gt;", rendered)
        self.assertIn("PR #1", rendered)


if __name__ == "__main__":
    unittest.main()
