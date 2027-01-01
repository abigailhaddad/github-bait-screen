import unittest
from unittest import mock

import evidence
import screen
import triage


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


class Verdict(unittest.TestCase):
    def sort(self, title="tool", readme="", account="2020-01-01", files=(("a.exe", 1),), reasons="x"):
        found = {"description": "", "created": "2026-01-10", "account_created": account, "readme": readme,
                 "files": list(files), "assets": []}
        return triage.verdict(f"o/{title}", {"reasons": reasons}, found)

    def test_free_thing_with_no_explanation(self):
        self.assertEqual(self.sort(title="free-robux"), "report")

    def test_brand_new_account_with_no_explanation(self):
        self.assertEqual(self.sort(account="2026-01-10"), "report")

    def test_explained_free_thing_is_only_a_look(self):
        self.assertEqual(self.sort(title="free-robux", readme="x" * 200), "look")

    def test_old_account_and_no_promise(self):
        self.assertEqual(self.sort(), "probably fine")

    def test_no_program(self):
        self.assertEqual(self.sort(title="free-robux", files=()), "probably fine")


class Groups(unittest.TestCase):
    def test_same_release_file(self):
        found = {"files": [], "assets": [["a.exe", 1, 0, "sha256:1"]], "links": ["https://github.com/x"], "readme": ""}
        self.assertEqual(triage.groups({"a/b": found, "c/d": found}),
                         [("same release file", "sha256:1", ["a/b", "c/d"])])


class Issue(unittest.TestCase):
    def test_address_is_inside_a_code_block(self):
        body = triage.issue_body([{"repo": "a/b", "reasons": "x", "search": "y"}])
        self.assertIn("```text\nhttps://github.com/a/b may", body)

    def test_no_issue_when_nothing_is_new(self):
        session = mock.Mock()
        triage.open_issues(session, "o/r", "o", [], "2026-01-01")
        session.post.assert_not_called()


class Page(unittest.TestCase):
    def test_names_are_not_links(self):
        row = dict.fromkeys(screen.FLAG_FIELDS, "")
        row.update(repo="a/b", status="up", first_seen="2026-01-01")
        page = triage.results_page({"a/b": row}, [], {"date": "2026-01-01", "examined": 1, "waiting": 0})
        self.assertIn("| `a/b` |", page)
        self.assertNotIn("github.com", page)


if __name__ == "__main__":
    unittest.main()
