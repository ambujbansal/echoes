#!/usr/bin/env python3
"""Print a lightweight GitHub triage report for Echoes.

Uses the same credential source as local git (`git credential fill`) so no
token needs to be pasted into the shell. Read-only.
"""

from __future__ import annotations

import json
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone

REPO = "ambujbansal/echoes"
API = "https://api.github.com"


def eprint(*args: object) -> None:
    print(*args, file=sys.stderr)


def token() -> str:
    out = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True,
        text=True,
        check=True,
    )
    for line in out.stdout.splitlines():
        if line.startswith("password="):
            return line.split("=", 1)[1]
    raise SystemExit("No GitHub credential found via `git credential fill`.")


def get(path: str, auth: str) -> object:
    req = urllib.request.Request(
        API + path,
        headers={
            "Authorization": f"Bearer {auth}",
            "User-Agent": "echoes-triage-report",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def age(iso: str) -> str:
    dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    days = (datetime.now(timezone.utc) - dt).days
    if days == 0:
        return "today"
    if days == 1:
        return "1d ago"
    return f"{days}d ago"


def main() -> int:
    try:
        auth = token()
    except Exception as ex:  # pragma: no cover - local env dependent
        eprint(f"error: {ex}")
        return 2

    try:
        repo = get(f"/repos/{REPO}", auth)
        issues = get(f"/repos/{REPO}/issues?state=open&per_page=100", auth)
        prs = get(f"/repos/{REPO}/pulls?state=open&per_page=50", auth)
        runs = get(f"/repos/{REPO}/actions/runs?per_page=10", auth)
    except urllib.error.HTTPError as ex:
        eprint(f"GitHub API error: {ex.code} {ex.reason}")
        return 2

    assert isinstance(repo, dict)
    assert isinstance(issues, list)
    assert isinstance(prs, list)
    assert isinstance(runs, dict)

    print(f"Echoes triage report - {REPO}")
    print(f"stars={repo.get('stargazers_count')} forks={repo.get('forks_count')} open_issues={repo.get('open_issues_count')}")
    print()

    print("Open PRs:")
    if not prs:
        print("  (none)")
    for pr in prs:
        assert isinstance(pr, dict)
        labels = [l["name"] for l in pr.get("labels", [])]
        print(
            f"  #{pr['number']} {pr['title']} | @{pr['user']['login']} | "
            f"updated {age(pr['updated_at'])} | labels={labels} | draft={pr.get('draft')}"
        )
        print(f"    {pr['html_url']}")
    print()

    real_issues = [i for i in issues if isinstance(i, dict) and "pull_request" not in i]
    needs_reply = []
    unassigned_help = []
    for issue in real_issues:
        labels = [l["name"] for l in issue.get("labels", [])]
        assignees = [a["login"] for a in issue.get("assignees", [])]
        item = (issue, labels, assignees)
        if "help wanted" in labels and not assignees:
            unassigned_help.append(item)
        # Heuristic: no maintainer comment yet and someone else spoke last / only opener.
        # We keep this conservative: flag issues with comments from non-maintainer only is hard
        # without fetching each thread; surface "help wanted" + unassigned + has comments as review.
        if "help wanted" in labels and issue.get("comments", 0) > 0 and not assignees:
            needs_reply.append(item)

    print("Open issues (help wanted / needs triage):")
    for issue, labels, assignees in [(i, [l["name"] for l in i.get("labels", [])], [a["login"] for a in i.get("assignees", [])]) for i in real_issues]:
        marker = ""
        if "help wanted" in labels and not assignees:
            marker = " [UNASSIGNED help wanted]"
        print(
            f"  #{issue['number']} {issue['title']} | @{issue['user']['login']} | "
            f"comments={issue.get('comments', 0)} updated={age(issue['updated_at'])} assignees={assignees} labels={labels}{marker}"
        )
        print(f"    {issue['html_url']}")
    if not real_issues:
        print("  (none)")
    print()

    print("Recent CI runs:")
    for run in runs.get("workflow_runs", [])[:8]:
        if not isinstance(run, dict):
            continue
        print(
            f"  {run.get('name')} | {run.get('head_branch')} {str(run.get('head_sha',''))[:7]} | "
            f"{run.get('event')} | {run.get('status')}/{run.get('conclusion')} | {age(run.get('created_at','1970-01-01T00:00:00Z'))}"
        )
        print(f"    {run.get('html_url')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
