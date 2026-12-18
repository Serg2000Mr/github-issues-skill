"""Offline acceptance checks: no token, network, or GitHub writes."""
import importlib.util
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

script = Path(__file__).resolve().parents[1] / "github-issues" / "scripts" / "issue.py"
spec = importlib.util.spec_from_file_location("issue_helper", script)
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


class Flow(unittest.TestCase):
    repo = "example/demo"
    actor = "example-user"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.body = Path(tmp.name) / "body.md"
        self.body.write_text("A reproducible observation.\n", encoding="utf-8")
        self.calls = []
        self.title = "Export omits the last row"
        self.text = self.body.read_text(encoding="utf-8").strip()
        self.bad_identity = self.pr = self.uncertain = self.bad_author = self.redirect = False
        self.url = "https://github.com/example/demo/issues/7"

    def api(self, method, endpoint, data=None):
        self.calls.append((method, endpoint))
        if endpoint == "user":
            return {"login": "other" if self.bad_identity else self.actor}
        if endpoint == "repos/" + self.repo:
            return {"full_name": "new/name" if self.redirect else self.repo,
                    "has_issues": True, "archived": False}
        is_comment = "comments" in endpoint
        if endpoint.endswith("issues/7") and self.pr:
            return {"number": 7, "pull_request": {}}
        if self.uncertain and method == "POST":
            raise tool.Problem("ambiguous server response")
        if is_comment:
            return {"id": 9, "body": self.text, "user": {"login": self.actor},
                    "issue_url": "https://api.github.com/repos/example/demo/issues/7",
                    "html_url": self.url + "#issuecomment-9"}
        return {"number": 7, "title": self.title, "body": self.text,
                "user": {"login": "other" if self.bad_author and method == "GET" else self.actor},
                "html_url": self.url}

    def run_flow(self, cmd, apply=False):
        args = [cmd, "--repo", self.repo, "--as", self.actor, "--body-file", str(self.body)]
        args += ["--title", self.title] if cmd == "create" else ["--number", "7"]
        if apply:
            args += ["--apply"]
        with patch.object(tool, "api", side_effect=self.api), redirect_stdout(io.StringIO()) as output:
            tool.run(args)
        return output.getvalue()

    def writes(self):
        return sum(m == "POST" for m, _ in self.calls)

    def test_dry_run_default(self):
        self.run_flow("create")
        self.assertEqual(self.writes(), 0)

    def test_creation_read_back(self):
        self.assertIn(self.url, self.run_flow("create", True))
        self.assertEqual(self.writes(), 1)
        self.assertEqual(self.calls[-1], ("GET", "repos/example/demo/issues/7"))

    def test_comment_read_back(self):
        self.assertIn("#issuecomment-9", self.run_flow("comment", True))
        self.assertEqual(self.writes(), 1)
        self.assertEqual(self.calls[-1], ("GET", "repos/example/demo/issues/comments/9"))

    def test_wrong_account(self):
        self.bad_identity = True
        with self.assertRaises(tool.Problem):
            self.run_flow("create", True)
        self.assertEqual(self.writes(), 0)

    def test_renamed_repo(self):
        self.redirect = True
        with self.assertRaises(tool.Problem):
            self.run_flow("create", True)
        self.assertEqual(self.writes(), 0)

    def test_pr_not_issue(self):
        self.pr = True
        with self.assertRaises(tool.Problem):
            self.run_flow("comment", True)
        self.assertEqual(self.writes(), 0)

    def test_token_like_string(self):
        self.body.write_text("Seen " + "gh" + "p_" + "x" * 36, encoding="utf-8")
        with self.assertRaises(tool.Problem):
            self.run_flow("create", True)
        self.assertEqual(self.writes(), 0)

    def test_post_timeout_never_retried(self):
        self.uncertain = True
        with self.assertRaises(tool.Problem):
            self.run_flow("comment", True)
        self.assertEqual(self.writes(), 1)

    def test_wrong_author_on_readback(self):
        self.bad_author = True
        with self.assertRaises(tool.Problem):
            self.run_flow("create", True)
        self.assertEqual(self.writes(), 1)


if __name__ == "__main__":
    unittest.main()
