import unittest
from unittest import mock

import screen


class Reasons(unittest.TestCase):
    def test_only_a_zip(self):
        self.assertTrue(screen.reasons(["README.md", "setup.zip"], [], ""))

    def test_release_only(self):
        self.assertTrue(screen.reasons(["README.md"], ["Installer.exe"], ""))

    def test_readme_link_only(self):
        self.assertTrue(screen.reasons(["README.md"], [], "[Download](https://example.invalid/a/b.rar)"))

    def test_any_source_code_clears_it(self):
        self.assertEqual(screen.reasons(["main.py", "setup.zip"], ["a.exe"], ""), [])

    def test_readme_and_picture_only(self):
        self.assertEqual(screen.reasons(["README.md", "a.png", "LICENSE"], [], "https://example.invalid/page"), [])


class Recheck(unittest.TestCase):
    def test_records_the_day_it_went(self):
        flags = {"a/b": {"repo": "a/b", "status": "up", "last_checked": "2026-01-01", "gone_on": ""}}
        with mock.patch.object(screen, "status", return_value="gone"):
            screen.recheck(None, flags, "2026-01-02")
        self.assertEqual((flags["a/b"]["status"], flags["a/b"]["gone_on"]), ("gone", "2026-01-02"))


class Page(unittest.TestCase):
    def test_names_are_not_links(self):
        row = dict.fromkeys(screen.FLAG_FIELDS, "")
        row.update(repo="a/b", status="up", first_seen="2026-01-01")
        page = screen.results_page({"a/b": row}, 1, 0, "2026-01-01")
        self.assertIn("| `a/b` |", page)
        self.assertNotIn("github.com", page)


if __name__ == "__main__":
    unittest.main()
