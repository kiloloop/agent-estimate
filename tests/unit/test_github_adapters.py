"""Unit tests for GitHub issue adapters."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from agent_estimate.adapters.github_adapter import GitHubAdapterError
from agent_estimate.adapters.github_ghcli import GitHubGhCliAdapter, _run_gh
from agent_estimate.audit import reset_audit_logger


def test_gh_cli_adapter_fetches_issues_by_number_and_label() -> None:
    def runner(args: list[str]) -> str:
        if args[:3] == ["gh", "issue", "view"]:
            return json.dumps({"number": 9, "title": "CLI title", "body": "CLI body"})
        if args[:3] == ["gh", "issue", "list"]:
            return json.dumps(
                [
                    {"number": 10, "title": "Label title", "body": "Body"},
                    {"number": 11, "title": "Second title", "body": ""},
                ],
            )
        raise AssertionError(f"unexpected args: {args}")

    adapter = GitHubGhCliAdapter(runner=runner)
    by_number = adapter.fetch_task_descriptions_by_numbers("acme/repo", [9])
    by_label = adapter.fetch_task_descriptions_by_label("acme/repo", "estimate")

    assert by_number == ["CLI title\n\nCLI body"]
    assert by_label == ["Label title\n\nBody", "Second title"]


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


def test_gh_cli_adapter_emits_api_audit_event(tmp_path: Path, monkeypatch) -> None:
    audit_log = tmp_path / "audit.jsonl"
    monkeypatch.setenv("AGENT_ESTIMATE_AUDIT_ENABLED", "1")
    monkeypatch.setenv("AGENT_ESTIMATE_AUDIT_DESTINATION", str(audit_log))
    monkeypatch.setenv("AGENT_ESTIMATE_AUDIT_LEVEL", "INFO")
    reset_audit_logger()

    def runner(args: list[str]) -> str:
        assert args[:3] == ["gh", "issue", "view"]
        return json.dumps({"number": 9, "title": "CLI title", "body": "CLI body"})

    adapter = GitHubGhCliAdapter(runner=runner)
    issues = adapter.fetch_issues_by_numbers("acme/repo", [9])

    reset_audit_logger()
    assert issues[0].number == 9
    events = [
        json.loads(line)
        for line in audit_log.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    api_event = next(event for event in events if event["event_type"] == "api_call")
    assert api_event["details"]["client"] == "gh"
    assert api_event["details"]["endpoint"] == "gh issue view"
    assert api_event["details"]["issue_number"] == 9
    assert "status" not in api_event["details"]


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
