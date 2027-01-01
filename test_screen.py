import unittest
from unittest import mock

import evidence
import screen


class Reasons(unittest.TestCase):
    def test_only_a_zip(self):
        self.assertTrue(screen.reasons(["README.md", "setup.zip"], [], "", "tool", "a/b"))

    def test_release_only(self):
        self.assertTrue(screen.reasons(["README.md"], ["Installer.exe"], "", "free robux", "a/b"))

    def test_readme_link_only(self):
        self.assertTrue(screen.reasons(["README.md"], [], "[Download](https://example.invalid/a/b.rar)", "tool", "a/b"))

    def test_honest_looking_release_is_not_flagged(self):
        self.assertEqual(screen.reasons(["README.md"], ["app.exe"], "", "my-app-releases", "a/b"), [])

    def test_link_to_own_releases_is_not_an_outside_link(self):
        readme = "https://github.com/a/b/releases/latest/download/app.exe"
        self.assertEqual(screen.reasons(["README.md"], ["app.exe"], readme, "my-app", "a/b"), [])

    def test_any_source_code_clears_it(self):
        self.assertEqual(screen.reasons(["main.py", "setup.zip"], ["a.exe"], "", "free robux", "a/b"), [])

    def test_readme_and_picture_only(self):
        self.assertEqual(screen.reasons(["README.md", "a.png", "LICENSE"], [], "https://example.invalid/page", "free robux", "a/b"), [])


class Recheck(unittest.TestCase):
    def test_records_the_day_it_went(self):
        flags = {"a/b": {"repo": "a/b", "status": "up", "last_checked": "2026-01-01", "gone_on": ""}}
        with mock.patch.object(screen, "status", return_value="gone"):
            screen.recheck(None, flags, "2026-01-02")
        self.assertEqual((flags["a/b"]["status"], flags["a/b"]["gone_on"]), ("gone", "2026-01-02"))


class Issue(unittest.TestCase):
    def test_address_is_inside_a_code_block(self):
        body = screen.issue_body([{"repo": "a/b", "reasons": "x", "search": "y"}])
        self.assertIn("```text\nhttps://github.com/a/b may", body)

    def test_no_issue_when_nothing_is_new(self):
        session = mock.Mock()
        screen.open_issues(session, "o/r", "o", [], "2026-01-01")
        session.post.assert_not_called()


class Evidence(unittest.TestCase):
    def test_strangers_text_cannot_make_a_link(self):
        e = dict.fromkeys(["description", "created", "pushed", "account_created"], "")
        e.update(commits=1, stars=0, forks=0, account_repos=1, files=[], assets=[], links=["https://x.invalid"],
                 readme="``` http://y.invalid")
        page = evidence.section("a/b", e)
        self.assertNotIn("http", page)
        self.assertEqual(page.count("```"), 2)


class Page(unittest.TestCase):
    def test_names_are_not_links(self):
        row = dict.fromkeys(screen.FLAG_FIELDS, "")
        row.update(repo="a/b", status="up", first_seen="2026-01-01")
        page = screen.results_page({"a/b": row}, 1, 0, "2026-01-01")
        self.assertIn("| `a/b` |", page)
        self.assertNotIn("github.com", page)


if __name__ == "__main__":
    unittest.main()
