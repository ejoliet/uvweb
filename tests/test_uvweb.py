import unittest
import uvweb


class TestUVWeb(unittest.TestCase):
    def test_remote(self):
        self.assertEqual(uvweb.repository("ejoliet/playground"), "https://github.com/ejoliet/playground.git")
        for name in ["../secret", "a/..", "a/b/c", "a/b.git?auth", "user@host/a"]:
            with self.assertRaises(ValueError):
                uvweb.repository(name)

    def test_scope(self):
        files = {"site/index.html": "a", "site2/index.html": "b", "other": "c"}
        self.assertEqual(uvweb.select_files(files, "site"), {"index.html":"a"})
        for path in ["../", "/etc", "site/../../", "a\\b"]:
            with self.assertRaises(ValueError):
                uvweb.select_files(files, path)

    def test_ui(self):
        self.assertTrue((uvweb.WEB / "app.js").is_file())
        self.assertEqual(uvweb.MIME[".wasm"], "application/wasm")

    def test_standalone(self):
        files = {"tools/diff.html": "a", "tools/private.txt": "b", "index.html": "c"}
        self.assertEqual(uvweb.select_files(files, "tools/diff.html"), {"index.html": "a"})
        for path in ("missing.html", "../diff.html", "/tools/diff.html"):
            with self.assertRaises(ValueError):
                uvweb.select_files(files, path)
