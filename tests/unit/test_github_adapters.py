"""Unit tests for GitHub issue adapters."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pytest

from agent_estimate.adapters.github_adapter import GitHubAdapterError
from agent_estimate.adapters.github_ghcli import GitHubGhCliAdapter, _run_gh
from agent_estimate.audit import reset_audit_logger


@pytest.fixture
def audit_events(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Turn the audit log on, and return a reader for its api_call events."""
    audit_log = tmp_path / "audit.jsonl"
    monkeypatch.setenv("AGENT_ESTIMATE_AUDIT_ENABLED", "1")
    monkeypatch.setenv("AGENT_ESTIMATE_AUDIT_DESTINATION", str(audit_log))
    monkeypatch.setenv("AGENT_ESTIMATE_AUDIT_LEVEL", "INFO")
    reset_audit_logger()

    def read() -> list[dict]:
        events = map(json.loads, audit_log.read_text(encoding="utf-8").splitlines())
        return [event for event in events if event["event_type"] == "api_call"]

    yield read
    reset_audit_logger()


class _FakeIssueList:
    """Answer ``gh api repos/acme/repo/issues?...`` from a list of REST items."""

    def __init__(self, items: list[dict[str, object]]) -> None:
        self.items = items
        self.queries: list[dict[str, list[str]]] = []

    def __call__(self, args: list[str]) -> str:
        assert args[:2] == ["gh", "api"]
        url = urlsplit(args[-1])
        assert url.path == "repos/acme/repo/issues"
        query = parse_qs(url.query)
        self.queries.append(query)
        size, page = int(query["per_page"][0]), int(query["page"][0])
        return json.dumps(self.items[(page - 1) * size : page * size])


def _issue(number: int) -> dict[str, object]:
    return {"number": number, "title": f"Issue {number}", "body": None}


def _pull(number: int) -> dict[str, object]:
    return {**_issue(number), "pull_request": {"url": "https://example.test"}}


def test_gh_cli_adapter_fetches_issues_and_pull_requests_by_number() -> None:
    calls: list[list[str]] = []

    def runner(args: list[str]) -> str:
        calls.append(args)
        if args[-1].endswith("/9"):
            return json.dumps({"number": 9, "title": "CLI title", "body": "CLI body"})
        return json.dumps(_pull(10))

    adapter = GitHubGhCliAdapter(runner=runner)

    assert adapter.fetch_task_descriptions_by_numbers("acme/repo", [9, 10]) == [
        "CLI title\n\nCLI body",
        "Issue 10",
    ]
    assert calls == [
        ["gh", "api", "repos/acme/repo/issues/9"],
        ["gh", "api", "repos/acme/repo/issues/10"],
    ]


def test_gh_cli_adapter_lists_label_issues_without_pull_requests() -> None:
    fake = _FakeIssueList([_issue(10), _pull(11), _issue(12)])
    adapter = GitHubGhCliAdapter(runner=fake)

    result = adapter.fetch_task_descriptions_by_label(
        "acme/repo", "C++ & help wanted?", state="closed"
    )

    assert result == ["Issue 10", "Issue 12"]
    assert fake.queries == [
        {
            "labels": ["C++ & help wanted?"],
            "state": ["closed"],
            "per_page": ["100"],
            "page": ["1"],
        }
    ]


def test_gh_cli_adapter_pages_past_pull_requests(recwarn: pytest.WarningsRecorder) -> None:
    fake = _FakeIssueList([*map(_pull, range(1, 201)), _issue(201)])

    issues = GitHubGhCliAdapter(runner=fake).fetch_issues_by_label("acme/repo", "estimate")

    assert [issue.number for issue in issues] == [201]
    assert [query["page"] for query in fake.queries] == [["1"], ["2"], ["3"]]
    assert not recwarn.list


@pytest.mark.parametrize(
    ("items", "returned", "pages", "message"),
    [
        ([_issue(n) for n in range(1500)], 1000, 10, "1000-item limit"),
        ([_pull(1), *(_issue(n) for n in range(1050))], 1000, 11, "1000-item limit"),
        ([_pull(n) for n in range(10_000)], 0, 99, "stopped after 99 pages"),
    ],
    ids=["issues", "last-page-overshoots", "pull-requests"],
)
def test_gh_cli_adapter_warns_when_a_label_list_is_cut_short(
    items: list[dict[str, object]],
    returned: int,
    pages: int,
    message: str,
    audit_events,
) -> None:
    fake = _FakeIssueList(items)

    with pytest.warns(RuntimeWarning, match=message):
        issues = GitHubGhCliAdapter(runner=fake).fetch_issues_by_label("acme/repo", "estimate")

    assert len(issues) == returned
    assert len(fake.queries) == pages
    *requests, warning = audit_events()
    assert [event["details"]["page"] for event in requests] == list(range(1, pages + 1))
    assert warning["outcome"] == "warning"
    assert warning["details"]["endpoint"] == "gh api repos/{owner}/{repo}/issues"
    assert warning["details"]["result_count"] == returned


@pytest.mark.parametrize(
    ("repo", "expected"),
    [
        ("acme/repo", ["repos/acme/repo/issues/9"]),
        ("GHE.example.com/acme/repo", ["--hostname", "ghe.example.com", "repos/acme/repo/issues/9"]),
        ("https://github.com/acme/repo", ["--hostname", "github.com", "repos/acme/repo/issues/9"]),
        (
            "https://www.github.com/acme/repo.git/",
            ["--hostname", "github.com", "repos/acme/repo/issues/9"],
        ),
        ("www.github.com/acme/repo", ["--hostname", "github.com", "repos/acme/repo/issues/9"]),
        (
            "https://github.com/acme/my%2Drepo%2Egit",
            ["--hostname", "github.com", "repos/acme/my-repo/issues/9"],
        ),
        (
            "git@ghe.example.com:acme/repo.git",
            ["--hostname", "ghe.example.com", "repos/acme/repo/issues/9"],
        ),
        (
            "ssh://git@ghe.example.com:22/acme/repo",
            ["--hostname", "ghe.example.com", "repos/acme/repo/issues/9"],
        ),
        # gh api would fill these placeholders from the current directory.
        ("{owner}/{repo}", ["repos/%7Bowner%7D/%7Brepo%7D/issues/9"]),
        ("acme/repo?x=1", ["repos/acme/repo%3Fx%3D1/issues/9"]),
    ],
)
def test_gh_cli_adapter_accepts_the_repo_forms_gh_does(repo: str, expected: list[str]) -> None:
    calls: list[list[str]] = []

    def runner(args: list[str]) -> str:
        calls.append(args)
        return json.dumps(_issue(9))

    GitHubGhCliAdapter(runner=runner).fetch_issues_by_numbers(repo, [9])

    assert calls == [["gh", "api", *expected]]


@pytest.mark.parametrize(
    "repo",
    [
        "repo",
        "acme/",
        "/acme/repo",
        "a/b/c/d",
        "https://github.com/acme",
        "https://github.com/acme/repo/issues",
        "https:///acme/repo",
        "https://github.com/acme/repo%2Fissues",
        "www./acme/repo",
        "https://[bad/acme/repo",
        "git@github.com",
    ],
)
def test_gh_cli_adapter_rejects_malformed_repo(repo: str) -> None:
    def runner(args: list[str]) -> str:
        raise AssertionError(f"unexpected gh call: {args}")

    with pytest.raises(GitHubAdapterError, match="OWNER/REPO"):
        GitHubGhCliAdapter(runner=runner).fetch_issues_by_numbers(repo, [9])


def test_gh_cli_adapter_wraps_invalid_json() -> None:
    adapter = GitHubGhCliAdapter(runner=lambda _: "not-json")

    with pytest.raises(GitHubAdapterError, match="invalid JSON"):
        adapter.fetch_issues_by_numbers("acme/repo", [9])


def test_gh_cli_adapter_wraps_missing_binary(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(*args, **kwargs):
        raise FileNotFoundError("gh")

    monkeypatch.setattr("agent_estimate.adapters.github_ghcli.subprocess.run", fake_run)

    adapter = GitHubGhCliAdapter()
    with pytest.raises(GitHubAdapterError, match="gh CLI not found"):
        adapter.fetch_issues_by_numbers("acme/repo", [9])


def test_gh_cli_adapter_emits_api_audit_event(audit_events) -> None:
    adapter = GitHubGhCliAdapter(runner=lambda _: json.dumps(_issue(9)))
    issues = adapter.fetch_issues_by_numbers("acme/repo", [9])

    assert issues[0].number == 9
    (api_event,) = audit_events()
    assert api_event["details"]["client"] == "gh"
    assert api_event["details"]["action"] == "github_issue_view"
    assert (
        api_event["details"]["endpoint"] == "gh api repos/{owner}/{repo}/issues/{issue_number}"
    )
    assert api_event["details"]["issue_number"] == 9
    assert "status" not in api_event["details"]


def test_gh_cli_adapter_audits_a_failed_call(audit_events) -> None:
    def runner(args: list[str]) -> str:
        raise GitHubAdapterError("HTTP 403")

    with pytest.raises(GitHubAdapterError, match="HTTP 403"):
        GitHubGhCliAdapter(runner=runner).fetch_issues_by_label("acme/repo", "estimate")

    (api_event,) = audit_events()
    assert api_event["outcome"] == "error"
    assert api_event["details"]["error_type"] == "GitHubAdapterError"
    assert api_event["details"]["label"] == "estimate"


def test_run_gh_decodes_utf8_under_an_ascii_locale() -> None:
    script = (
        "import sys\n"
        "from agent_estimate.adapters.github_ghcli import _run_gh\n"
        "child = 'import sys; sys.stdout.buffer.write(bytes([0x43, 0x61, 0x66, 0xC3, 0xA9]))'\n"
        "print(ascii(_run_gh([sys.executable, '-c', child])))\n"
    )
    env = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
    result = subprocess.run(
        [sys.executable, "-c", script], env=env, check=False, capture_output=True
    )
    assert result.returncode == 0, result.stderr.decode()
    assert result.stdout.decode().strip() == r"'Caf\xe9'"


def test_run_gh_reports_malformed_output_as_an_adapter_error() -> None:
    child = "import sys; sys.stdout.buffer.write(bytes([0xFF]))"
    with pytest.raises(GitHubAdapterError, match="not valid UTF-8"):
        _run_gh([sys.executable, "-c", child])


def test_run_gh_reports_failure_detail_even_when_it_is_malformed() -> None:
    child = "import sys; sys.stderr.buffer.write(b'HTTP 401 ' + bytes([0xFF])); sys.exit(1)"
    with pytest.raises(GitHubAdapterError, match="HTTP 401"):
        _run_gh([sys.executable, "-c", child])
