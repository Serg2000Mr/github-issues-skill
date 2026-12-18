"""Create a GitHub issue or add a comment (GitHub.com). Requires Python 3 and gh."""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path


class Problem(Exception):
    """Safe diagnostic: never print tokens, request bodies, or raw transport logs."""


def api(method, endpoint, data=None):
    cmd = ["gh", "api", "--hostname", "github.com", "--method", method, endpoint]
    payload = None
    if data is not None:
        cmd += ["--input", "-"]
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
    env = os.environ.copy()
    env.pop("GH_DEBUG", None)
    env["GH_PROMPT_DISABLED"] = "1"
    try:
        result = subprocess.run(cmd, input=payload, capture_output=True, env=env, timeout=45)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Problem(f"{method} {endpoint}: gh unavailable or timed out.") from exc
    if result.returncode:
        status = re.search(rb"HTTP\s+(\d{3})", result.stderr)
        hint = " (HTTP " + status.group(1).decode() + ")" if status else ""
        raise Problem(f"{method} {endpoint} failed{hint}; check access, API limits and repository policy.")
    try:
        doc = json.loads(result.stdout.decode("utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise Problem(f"{method} {endpoint}: unreadable response.") from exc
    if not isinstance(doc, dict):
        raise Problem(f"{method} {endpoint}: unexpected response.")
    return doc


BLOCKED = re.compile(
    r"(?:\bgh[opsur]_[A-Za-z0-9]{16,}|\bgithub_pat_[A-Za-z0-9_]{16,}"
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----|^\s*Authorization\s*:|^\s*(?:Set-)?Cookie\s*:)",
    re.IGNORECASE | re.MULTILINE,
)


def run(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=("create", "comment"))
    p.add_argument("--repo", required=True, metavar="OWNER/REPO")
    p.add_argument("--as", required=True, dest="actor", metavar="LOGIN")
    p.add_argument("--body-file", required=True, type=Path, help="UTF-8 Markdown draft")
    p.add_argument("--title", help="Issue title, for create only")
    p.add_argument("--number", type=int, help="Issue number, for comment only")
    p.add_argument("--apply", action="store_true", help="Send one authorized write; default is read-only")
    a = p.parse_args(argv)
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", a.repo) or a.repo.split("/")[1] in (".", ".."):
        raise Problem("Expected OWNER/REPO, not a URL.")
    if not re.fullmatch(r"[A-Za-z0-9-]+", a.actor):
        raise Problem("Expected the public GitHub account login.")
    create = a.action == "create"
    if create and (not a.title or not a.title.strip() or a.number is not None):
        raise Problem("create needs --title, not --number.")
    if not create and (a.number is None or a.number < 1 or a.title is not None):
        raise Problem("comment needs a positive --number, not --title.")
    try:
        body = a.body_file.read_text(encoding="utf-8-sig").strip()
    except (OSError, UnicodeError) as exc:
        raise Problem("Cannot read Markdown draft as UTF-8.") from exc
    if not body or BLOCKED.search((a.title or "") + "\n" + body):
        raise Problem("Empty body or possible credential/header in draft; redact and retry.")
    if api("GET", "user").get("login", "").casefold() != a.actor.casefold():
        raise Problem("Authenticated account differs from --as. Nothing sent.")
    base = "repos/" + a.repo
    repo = api("GET", base)
    if (repo.get("full_name", "").casefold() != a.repo.casefold()
            or repo.get("archived") is not False or repo.get("has_issues") is not True):
        raise Problem("Wrong, renamed, archived repository or Issues disabled.")
    issues = base + "/issues"
    if not create:
        issue = api("GET", f"{issues}/{a.number}")
        if issue.get("number") != a.number or "pull_request" in issue or issue.get("locked"):
            raise Problem("Not the intended unlocked issue. Nothing sent.")
    print(f"{a.action}: {a.repo}" + ("" if create else f"#{a.number}") + f" as {a.actor}")
    if not a.apply:
        print("Read-only preflight passed. No write attempted or proven.")
        return
    payload = {"body": body}
    if create:
        payload["title"] = a.title.strip()
    target = issues if create else f"{issues}/{a.number}/comments"
    try:
        made = api("POST", target, payload)
        key = made.get("number" if create else "id")
        if type(key) is not int or key < 1:
            raise Problem("Response missing object ID.")
        endpoint = f"{issues}/{key}" if create else f"{issues}/comments/{key}"
        reread = api("GET", endpoint)
        expected = f"https://github.com/{repo['full_name']}/issues/{key if create else a.number}"
        if not create:
            expected += f"#issuecomment-{key}"
        if (reread.get("html_url", "").casefold() != expected.casefold()
                or reread.get("user", {}).get("login", "").casefold() != a.actor.casefold()
                or reread.get("body", "").replace("\r\n", "\n") != body
                or (create and reread.get("title") != payload["title"])):
            raise Problem("Read-back did not match expected object, author or content.")
    except Problem as exc:
        raise Problem(f"{exc} Write not verified. Inspect the issue list or thread; do not blindly repeat.") from exc
    print(reread["html_url"])


if __name__ == "__main__":
    try:
        run()
    except Problem as error:
        sys.exit(str(error))
