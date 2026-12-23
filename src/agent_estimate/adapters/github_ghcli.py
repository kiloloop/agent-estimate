"""GitHub CLI adapter for issue ingestion."""

from __future__ import annotations

import json
import subprocess
import time
import warnings
from collections.abc import Callable, Sequence
from urllib.parse import quote, unquote, urlencode, urlsplit

from agent_estimate.adapters.github_adapter import (
    GitHubAdapterError,
    GitHubIssue,
    build_task_description,
)
from agent_estimate.audit import emit_audit_event

_ISSUE_LIST_LIMIT = 1000
_PAGE_SIZE = 100
# GitHub answers 422 to page numbers that reach 10,000 items.
_MAX_PAGES = 99
_URL_PREFIXES = ("ssh:", "git+ssh:", "git:", "http:", "git+https:", "https:")


class GitHubGhCliAdapter:
    """Fetch GitHub issues through ``gh api`` REST calls.

    ``gh issue`` uses GraphQL, which the GitHub proxy in Anthropic-hosted Claude
    Code sessions rejects.
    """

    def __init__(self, runner: Callable[[list[str]], str] | None = None) -> None:
        self._runner = runner or _run_gh

    def fetch_issues_by_numbers(self, repo: str, issue_numbers: Sequence[int]) -> list[GitHubIssue]:
        """Fetch specific issues or pull requests by number."""
        host, repo_path = _parse_repo(repo)
        issues: list[GitHubIssue] = []
        for issue_number in issue_numbers:
            payload = self._get(
                host,
                f"{repo_path}/issues/{issue_number}",
                action="github_issue_view",
                endpoint="gh api repos/{owner}/{repo}/issues/{issue_number}",
                repo=repo,
                issue_number=issue_number,
            )
            if not isinstance(payload, dict):
                raise GitHubAdapterError(f"Unexpected GitHub issue output: {payload!r}")
            issues.append(_parse_issue(payload))
        return issues

    def fetch_issues_by_label(
        self,
        repo: str,
        label: str,
        *,
        state: str = "open",
    ) -> list[GitHubIssue]:
        """Fetch issues by label, up to the 1000-item limit."""
        host, repo_path = _parse_repo(repo)
        event = {
            "action": "github_issue_list",
            "endpoint": "gh api repos/{owner}/{repo}/issues",
            "repo": repo,
            "label": label,
            "state": state,
        }
        issues: list[GitHubIssue] = []
        complete = False
        for page in range(1, _MAX_PAGES + 1):
            query = urlencode(
                {"labels": label, "state": state, "per_page": _PAGE_SIZE, "page": page},
                quote_via=quote,
            )
            payload = self._get(host, f"{repo_path}/issues?{query}", page=page, **event)
            if not isinstance(payload, list):
                raise GitHubAdapterError(f"Unexpected GitHub issue list output: {payload!r}")
            # The REST issues list includes pull requests.
            issues.extend(_parse_issue(raw) for raw in payload if "pull_request" not in raw)
            complete = len(payload) < _PAGE_SIZE and len(issues) <= _ISSUE_LIST_LIMIT
            if complete or len(issues) >= _ISSUE_LIST_LIMIT:
                break
        issues = issues[:_ISSUE_LIST_LIMIT]
        if not complete:
            reason = (
                f"returned the {_ISSUE_LIST_LIMIT}-item limit"
                if len(issues) == _ISSUE_LIST_LIMIT
                else f"stopped after {_MAX_PAGES} pages"
            )
            warnings.warn(
                f"GitHub issue list {reason}; results may be truncated",
                RuntimeWarning,
                stacklevel=2,
            )
            emit_audit_event(
                "api_call",
                outcome="warning",
                level="WARNING",
                client="gh",
                result_count=len(issues),
                limit=_ISSUE_LIST_LIMIT,
                **event,
            )
        return issues

    def _get(
        self, host: str | None, path: str, *, action: str, endpoint: str, **details: object
    ) -> object:
        """Run one REST GET through gh, audit it, and return the decoded JSON."""
        args = ["gh", "api", *(["--hostname", host] if host else []), path]
        started_at = time.perf_counter()
        try:
            output = self._runner(args)
        except Exception as exc:
            emit_audit_event(
                "api_call",
                action=action,
                outcome="error",
                duration_ms=(time.perf_counter() - started_at) * 1000.0,
                client="gh",
                endpoint=endpoint,
                error_type=type(exc).__name__,
                **details,
            )
            raise
        emit_audit_event(
            "api_call",
            action=action,
            duration_ms=(time.perf_counter() - started_at) * 1000.0,
            client="gh",
            endpoint=endpoint,
            **details,
        )
        return _load_json(output, "gh api")

    def fetch_task_descriptions_by_numbers(
        self,
        repo: str,
        issue_numbers: Sequence[int],
    ) -> list[str]:
        """Fetch issues by number and return task descriptions."""
        return [issue.task_description for issue in self.fetch_issues_by_numbers(repo, issue_numbers)]

    def fetch_task_descriptions_by_label(
        self,
        repo: str,
        label: str,
        *,
        state: str = "open",
    ) -> list[str]:
        """Fetch labeled issues and return task descriptions."""
        return [issue.task_description for issue in self.fetch_issues_by_label(repo, label, state=state)]


def _run_gh(args: list[str]) -> str:
    try:
        result = subprocess.run(args, check=False, capture_output=True)
    except OSError as exc:
        raise GitHubAdapterError(
            "gh CLI not found; --issues needs it. Install it from https://cli.github.com "
            "and sign in with: gh auth login",
        ) from exc
    if result.returncode != 0:
        detail = (result.stderr.strip() or result.stdout.strip()).decode("utf-8", errors="replace")
        raise GitHubAdapterError(f"gh command failed ({' '.join(args)}): {detail}")
    try:
        # gh writes UTF-8 whatever the host locale is.
        return result.stdout.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise GitHubAdapterError(f"gh returned output that is not valid UTF-8: {exc}") from exc


def _parse_repo(repo: str) -> tuple[str | None, str]:
    """Return the host, if named, and REST path for any repo form ``gh --repo`` accepts."""
    invalid = GitHubAdapterError(f'expected the "[HOST/]OWNER/REPO" format, got {repo!r}')
    if repo.startswith(("git@", *_URL_PREFIXES)):
        url = f"ssh://{repo.replace(':', '/', 1)}" if repo.startswith("git@") else repo
        try:
            parsed = urlsplit(url)
        except ValueError as exc:
            raise invalid from exc
        path = unquote(parsed.path).strip("/").removesuffix(".git")
        parts = [parsed.hostname or "", *path.split("/")]
        valid = len(parts) == 3
    else:
        parts = repo.split("/")
        valid = len(parts) in (2, 3)
    if len(parts) == 3:
        parts[0] = parts[0].lower().removeprefix("www.")
    if not valid or not all(parts):
        raise invalid
    *hosts, owner, name = parts
    # With no host named, gh uses GH_HOST or the host it is signed in to.
    host_arg = hosts[0] if hosts else None
    return host_arg, f"repos/{quote(owner, safe='')}/{quote(name, safe='')}"


def _load_json(output: str, command: str) -> object:
    try:
        return json.loads(output)
    except json.JSONDecodeError as exc:
        raise GitHubAdapterError(f"{command} returned invalid JSON: {exc}") from exc


def _parse_issue(payload: dict[str, object]) -> GitHubIssue:
    number = int(payload["number"])
    title = str(payload.get("title", ""))
    body = str(payload.get("body") or "")
    return GitHubIssue(
        number=number,
        title=title,
        body=body,
        task_description=build_task_description(title=title, body=body),
    )
