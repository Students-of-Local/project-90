"""Pure, deterministic trust and publish-gate decision logic for Project 90.

Trust rule (no commit signing, no key allowlist):
  A pull request is TRUSTED only if ALL of the following hold:
    (a) pull_request.user.login == 'baney75' (case-insensitive exact match;
        includes Donovan's agents acting through that GitHub account).
    (b) pull_request.head.repo.full_name == repository (case-insensitive exact
        match) AND pull_request.head.repo.fork is False (same-repo branch).
    (c) For code-pushing actions (opened, reopened, synchronize,
        ready_for_review), sender.login == 'baney75' (case-insensitive exact
        match), so a collaborator pushing onto baney75's branch loses trust.

  Commit author/committer names and emails are never inspected (free text,
  spoofable). Any missing, malformed, or unknown field fails closed to GATED.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any, Literal

TRUSTED_LOGIN = "baney75"

CODE_PUSH_ACTIONS = frozenset(
    {
        "opened",
        "reopened",
        "synchronize",
        "ready_for_review",
    }
)

SUPPORTED_PR_ACTIONS = frozenset(
    {
        "opened",
        "reopened",
        "synchronize",
        "ready_for_review",
        "edited",
        "converted_to_draft",
    }
)

SUPPORTED_REVIEW_ACTIONS = frozenset(
    {
        "submitted",
        "dismissed",
        "edited",
    }
)

DECISIVE_REVIEW_STATES = frozenset(
    {
        "APPROVED",
        "CHANGES_REQUESTED",
        "DISMISSED",
    }
)

STAGE1_CHECK_NAME = "Stage 1: Deep Security & Virus Scan (Zero Execution)"
STAGE2_CHECK_NAME = "Stage 2: Unit Tests, P90 Certification & Catalog Integrity"
APPROVAL_CHECK_NAME = "needs-donovan-approval"

REQUIRED_CHECKS = (
    STAGE1_CHECK_NAME,
    STAGE2_CHECK_NAME,
    APPROVAL_CHECK_NAME,
)

GREEN_CHECK_CONCLUSIONS = frozenset({"success"})

TrustLevel = Literal["trusted", "gated"]
AutoMergeAction = Literal["enable", "disable", "none"]


@dataclass(frozen=True)
class Classification:
    trust: TrustLevel
    reason: str
    author_login: str | None = None
    sender_login: str | None = None
    head_repo: str | None = None
    base_repo: str | None = None
    head_is_fork: bool | None = None
    action: str | None = None
    head_sha: str | None = None
    untrusted_sender_push: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ApprovalResult:
    passed: bool
    trust: TrustLevel
    reason: str
    head_sha: str | None = None
    latest_review_state: str | None = None
    latest_review_commit_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AutoMergeDecision:
    action: AutoMergeAction
    trust: TrustLevel
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class MergeEligibility:
    eligible: bool
    manual_merge_ready: bool
    trust: TrustLevel
    auto_merge_enabled: bool
    all_required_checks_green: bool
    check_results: dict[str, bool]
    blocking_reasons: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _non_empty_str(value: Any) -> str | None:
    if isinstance(value, str):
        stripped = value.strip()
        if stripped:
            return stripped
    return None


def _exact_login_match(login: str | None, expected: str) -> bool:
    if not login or not expected:
        return False
    return login.lower() == expected.lower()


def _extract_repo_full_name(event: Mapping[str, Any], repository: str | None) -> tuple[str | None, str | None]:
    """Return (repo_full_name, error_reason). Fails closed on missing or mismatched repo."""
    repo_obj = event.get("repository")
    event_repo = _non_empty_str(repo_obj.get("full_name")) if isinstance(repo_obj, Mapping) else None
    arg_repo = _non_empty_str(repository)

    if arg_repo and "/" not in arg_repo:
        return None, f"invalid repository identifier {arg_repo!r}"
    if event_repo and "/" not in event_repo:
        return None, f"invalid event repository.full_name {event_repo!r}"

    if arg_repo and event_repo and arg_repo.lower() != event_repo.lower():
        return None, f"repository mismatch: event has {event_repo!r}, expected {arg_repo!r}"

    resolved = arg_repo or event_repo
    if not resolved:
        return None, "missing repository full_name"
    return resolved, None


def classify(
    event: Any,
    *,
    repository: str | None = None,
    trusted_login: str = TRUSTED_LOGIN,
) -> Classification:
    """Classify a GitHub pull_request_target / pull_request_review event as 'trusted' or 'gated'.

    Fails closed to 'gated' on any missing, unknown, or malformed field.
    """
    if not isinstance(event, Mapping):
        return Classification(trust="gated", reason="malformed event: expected JSON object")

    action = _non_empty_str(event.get("action"))
    if not action:
        return Classification(trust="gated", reason="missing event action")
    if action not in SUPPORTED_PR_ACTIONS and action not in SUPPORTED_REVIEW_ACTIONS:
        return Classification(trust="gated", action=action, reason=f"unsupported event action {action!r}")

    repo_full_name, repo_err = _extract_repo_full_name(event, repository)
    if repo_err or not repo_full_name:
        return Classification(trust="gated", action=action, reason=repo_err or "missing repository")

    pr = event.get("pull_request")
    if not isinstance(pr, Mapping):
        return Classification(trust="gated", action=action, base_repo=repo_full_name, reason="missing pull_request object")

    user_obj = pr.get("user")
    author_login = _non_empty_str(user_obj.get("login")) if isinstance(user_obj, Mapping) else None
    sender_obj = event.get("sender")
    sender_login = _non_empty_str(sender_obj.get("login")) if isinstance(sender_obj, Mapping) else None

    head = pr.get("head")
    head_sha = _non_empty_str(head.get("sha")) if isinstance(head, Mapping) else None
    head_repo_obj = head.get("repo") if isinstance(head, Mapping) else None
    head_repo_full_name = (
        _non_empty_str(head_repo_obj.get("full_name")) if isinstance(head_repo_obj, Mapping) else None
    )
    raw_head_fork = head_repo_obj.get("fork") if isinstance(head_repo_obj, Mapping) else None
    head_is_fork = raw_head_fork if type(raw_head_fork) is bool else None

    base = pr.get("base")
    base_repo_obj = base.get("repo") if isinstance(base, Mapping) else None
    base_repo_full_name = (
        _non_empty_str(base_repo_obj.get("full_name")) if isinstance(base_repo_obj, Mapping) else None
    )

    common = {
        "author_login": author_login,
        "sender_login": sender_login,
        "head_repo": head_repo_full_name,
        "base_repo": base_repo_full_name or repo_full_name,
        "head_is_fork": head_is_fork,
        "action": action,
        "head_sha": head_sha,
    }

    if not author_login:
        return Classification(trust="gated", reason="missing pull_request.user.login", **common)
    if not isinstance(head, Mapping) or not head_sha:
        return Classification(trust="gated", reason="missing pull_request.head.sha", **common)
    if not isinstance(head_repo_obj, Mapping) or not head_repo_full_name:
        return Classification(trust="gated", reason="missing pull_request.head.repo.full_name", **common)
    if head_is_fork is None:
        return Classification(trust="gated", reason="missing or non-boolean pull_request.head.repo.fork", **common)

    if base_repo_full_name and base_repo_full_name.lower() != repo_full_name.lower():
        return Classification(
            trust="gated",
            reason=f"pull_request.base.repo.full_name {base_repo_full_name!r} != {repo_full_name!r}",
            **common,
        )

    author_trusted = _exact_login_match(author_login, trusted_login)
    same_repo_non_fork = (head_repo_full_name.lower() == repo_full_name.lower()) and (head_is_fork is False)

    # Rule (b): same-repo branch, never a fork
    if head_is_fork is True:
        return Classification(
            trust="gated",
            reason=f"fork PR ({head_repo_full_name}) is always gated",
            **common,
        )
    if not same_repo_non_fork:
        return Classification(
            trust="gated",
            reason=f"head repo {head_repo_full_name!r} does not match {repo_full_name!r}",
            **common,
        )

    # Rule (a): exact case-insensitive match on pull_request.user.login
    if not author_trusted:
        return Classification(
            trust="gated",
            reason=f"PR author {author_login!r} is not {trusted_login!r}",
            **common,
        )

    # Rule (c): code-pushing events must be sent by trusted_login
    if action in CODE_PUSH_ACTIONS:
        if not sender_login:
            return Classification(
                trust="gated",
                reason=f"missing sender.login on code-push action {action!r}",
                untrusted_sender_push=True,
                **common,
            )
        if not _exact_login_match(sender_login, trusted_login):
            return Classification(
                trust="gated",
                reason=f"sender {sender_login!r} pushed on code-push action {action!r}; only {trusted_login!r} retains trust",
                untrusted_sender_push=True,
                **common,
            )

    return Classification(
        trust="trusted",
        reason=f"same-repo non-fork PR by {author_login} (action={action}, sender={sender_login or 'n/a'})",
        **common,
    )


def _select_latest_decisive_review(
    reviews: list[Any],
    *,
    trusted_login: str,
) -> tuple[str, str | None] | None:
    """Return (state_upper, commit_id) for trusted_login's latest decisive review, or None."""
    decisive: list[tuple[int, dict[str, Any], str, str | None]] = []
    for idx, item in enumerate(reviews):
        if not isinstance(item, Mapping):
            continue
        user_obj = item.get("user")
        reviewer = _non_empty_str(user_obj.get("login")) if isinstance(user_obj, Mapping) else None
        if not _exact_login_match(reviewer, trusted_login):
            continue
        raw_state = _non_empty_str(item.get("state"))
        if not raw_state:
            continue
        state_upper = raw_state.upper()
        if state_upper not in DECISIVE_REVIEW_STATES:
            continue
        commit_id = _non_empty_str(item.get("commit_id"))
        decisive.append((idx, dict(item), state_upper, commit_id))

    if not decisive:
        return None

    if all(_non_empty_str(entry[1].get("submitted_at")) is not None for entry in decisive):
        decisive.sort(
            key=lambda entry: (
                str(entry[1].get("submitted_at")),
                entry[1].get("id") if type(entry[1].get("id")) is int else 0,
                entry[0],
            )
        )
    elif all(type(entry[1].get("id")) is int for entry in decisive):
        decisive.sort(key=lambda entry: (int(entry[1]["id"]), entry[0]))

    _, _, latest_state, latest_commit_id = decisive[-1]
    return latest_state, latest_commit_id


def approval_status(
    event: Any,
    reviews: Any = None,
    *,
    repository: str | None = None,
    trusted_login: str = TRUSTED_LOGIN,
) -> ApprovalResult:
    """Evaluate the 'needs-donovan-approval' gate for a PR event and its reviews list.

    Passes if the PR is trusted, OR if trusted_login's latest decisive review is
    APPROVED and its commit_id equals the PR's current head sha.
    """
    classification = classify(event, repository=repository, trusted_login=trusted_login)
    head_sha = classification.head_sha

    if classification.trust == "trusted":
        return ApprovalResult(
            passed=True,
            trust="trusted",
            reason=f"trusted PR bypasses human approval ({classification.reason})",
            head_sha=head_sha,
        )

    if not head_sha:
        return ApprovalResult(
            passed=False,
            trust="gated",
            reason=f"cannot verify approval without pull_request.head.sha ({classification.reason})",
            head_sha=None,
        )

    if not isinstance(reviews, list):
        return ApprovalResult(
            passed=False,
            trust="gated",
            reason=f"gated PR requires {trusted_login} approval (no review list provided)",
            head_sha=head_sha,
        )

    latest = _select_latest_decisive_review(reviews, trusted_login=trusted_login)
    if latest is None:
        return ApprovalResult(
            passed=False,
            trust="gated",
            reason=f"gated PR awaiting APPROVED review from {trusted_login} on {head_sha[:12]}",
            head_sha=head_sha,
        )

    latest_state, latest_commit_id = latest
    if latest_state != "APPROVED":
        return ApprovalResult(
            passed=False,
            trust="gated",
            reason=f"{trusted_login}'s latest review state is {latest_state} (revokes approval)",
            head_sha=head_sha,
            latest_review_state=latest_state,
            latest_review_commit_id=latest_commit_id,
        )

    if not latest_commit_id or latest_commit_id != head_sha:
        return ApprovalResult(
            passed=False,
            trust="gated",
            reason=(
                f"{trusted_login}'s approval is stale "
                f"(approved commit {latest_commit_id or 'missing'}, current head {head_sha})"
            ),
            head_sha=head_sha,
            latest_review_state=latest_state,
            latest_review_commit_id=latest_commit_id,
        )

    return ApprovalResult(
        passed=True,
        trust="gated",
        reason=f"gated PR approved by {trusted_login} for current head {head_sha[:12]}",
        head_sha=head_sha,
        latest_review_state=latest_state,
        latest_review_commit_id=latest_commit_id,
    )


def auto_merge_action(
    event: Any,
    checks: Mapping[str, Any] | None = None,
    *,
    repository: str | None = None,
    trusted_login: str = TRUSTED_LOGIN,
) -> AutoMergeDecision:
    """Decide whether the workflow should 'enable', 'disable', or take 'none' action on auto-merge.

    - 'enable' ONLY for open, non-draft, trusted pull_request_target events.
    - 'disable' if a gated PR has auto-merge enabled, if an untrusted sender pushed
      to a previously trusted PR, or if a trusted PR was converted to draft.
    - 'none' otherwise (never enable on gated, draft, closed, malformed, or review events).
    """
    _ = checks  # GitHub enforces required status checks at merge time; see merge_eligibility().
    classification = classify(event, repository=repository, trusted_login=trusted_login)

    if not isinstance(event, Mapping):
        return AutoMergeDecision(action="none", trust="gated", reason="malformed event payload")
    pr = event.get("pull_request")
    if not isinstance(pr, Mapping):
        return AutoMergeDecision(action="none", trust="gated", reason="missing pull_request payload")

    pr_state = _non_empty_str(pr.get("state"))
    if pr_state and pr_state.lower() != "open":
        return AutoMergeDecision(
            action="none",
            trust=classification.trust,
            reason=f"PR state is {pr_state!r}; no auto-merge change",
        )

    has_auto_merge = bool(pr.get("auto_merge"))

    if classification.trust == "gated":
        if classification.untrusted_sender_push:
            return AutoMergeDecision(
                action="disable",
                trust="gated",
                reason=f"disable auto-merge after untrusted sender push: {classification.reason}",
            )
        if has_auto_merge:
            return AutoMergeDecision(
                action="disable",
                trust="gated",
                reason=f"disable auto-merge on gated PR: {classification.reason}",
            )
        return AutoMergeDecision(
            action="none",
            trust="gated",
            reason=f"gated PR never auto-merges: {classification.reason}",
        )

    # Trusted PR handling
    is_draft = pr.get("draft") is True or classification.action == "converted_to_draft"
    if is_draft:
        if has_auto_merge or classification.action == "converted_to_draft":
            return AutoMergeDecision(
                action="disable",
                trust="trusted",
                reason="trusted PR is in draft; disable auto-merge until ready_for_review",
            )
        return AutoMergeDecision(
            action="none",
            trust="trusted",
            reason="trusted PR is in draft; do not enable auto-merge",
        )

    # Review events never enable auto-merge
    if isinstance(event.get("review"), Mapping) or classification.action in {"submitted", "dismissed"}:
        return AutoMergeDecision(
            action="none",
            trust="trusted",
            reason="review event does not enable auto-merge",
        )

    return AutoMergeDecision(
        action="enable",
        trust="trusted",
        reason=f"enable auto-merge for trusted PR: {classification.reason}",
    )


def _is_check_green(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in GREEN_CHECK_CONCLUSIONS
    return False


def merge_eligibility(
    event: Any,
    checks: Mapping[str, Any] | None,
    reviews: Any = None,
    *,
    repository: str | None = None,
    trusted_login: str = TRUSTED_LOGIN,
    auto_merge_enabled: bool | None = None,
) -> MergeEligibility:
    """Model GitHub's final auto-merge condition for behavior tests.

    Final auto-merge condition:
      PR is open & non-draft
      AND PR is trusted with auto-merge enabled
      AND all required checks are green:
        - Stage 1: Deep Security & Virus Scan (Zero Execution)
        - Stage 2: Unit Tests, P90 Certification & Catalog Integrity
        - needs-donovan-approval
    """
    classification = classify(event, repository=repository, trusted_login=trusted_login)
    approval = approval_status(event, reviews, repository=repository, trusted_login=trusted_login)
    am_decision = auto_merge_action(event, checks, repository=repository, trusted_login=trusted_login)

    effective_auto_merge = (
        (am_decision.action == "enable") if auto_merge_enabled is None else bool(auto_merge_enabled)
    )
    if classification.trust != "trusted":
        effective_auto_merge = False

    checks_map = checks if isinstance(checks, Mapping) else {}
    stage1_green = _is_check_green(checks_map.get(STAGE1_CHECK_NAME))
    stage2_green = _is_check_green(checks_map.get(STAGE2_CHECK_NAME))
    if APPROVAL_CHECK_NAME in checks_map:
        approval_green = approval.passed and _is_check_green(checks_map.get(APPROVAL_CHECK_NAME))
    else:
        approval_green = approval.passed

    check_results = {
        STAGE1_CHECK_NAME: stage1_green,
        STAGE2_CHECK_NAME: stage2_green,
        APPROVAL_CHECK_NAME: approval_green,
    }
    all_green = all(check_results.values())

    blocking_reasons: list[str] = []
    pr = event.get("pull_request") if isinstance(event, Mapping) else None
    pr_open_and_ready = True
    if not isinstance(pr, Mapping):
        pr_open_and_ready = False
        blocking_reasons.append("missing pull_request payload")
    else:
        pr_state = _non_empty_str(pr.get("state"))
        if pr_state and pr_state.lower() != "open":
            pr_open_and_ready = False
            blocking_reasons.append(f"PR is not open (state={pr_state})")
        if pr.get("draft") is True or classification.action == "converted_to_draft":
            pr_open_and_ready = False
            blocking_reasons.append("PR is a draft")

    if not stage1_green:
        blocking_reasons.append(f"required check failed or missing: {STAGE1_CHECK_NAME}")
    if not stage2_green:
        blocking_reasons.append(f"required check failed or missing: {STAGE2_CHECK_NAME}")
    if not approval_green:
        blocking_reasons.append(f"required check failed: {APPROVAL_CHECK_NAME} ({approval.reason})")

    manual_merge_ready = pr_open_and_ready and all_green

    if classification.trust != "trusted":
        blocking_reasons.append("gated PR never auto-merges; manual merge only")
    elif not effective_auto_merge:
        blocking_reasons.append(f"auto-merge is not enabled ({am_decision.reason})")

    eligible = (
        pr_open_and_ready
        and classification.trust == "trusted"
        and effective_auto_merge
        and all_green
    )

    return MergeEligibility(
        eligible=eligible,
        manual_merge_ready=manual_merge_ready,
        trust=classification.trust,
        auto_merge_enabled=effective_auto_merge,
        all_required_checks_green=all_green,
        check_results=check_results,
        blocking_reasons=blocking_reasons,
    )


def load_json_file(path: Path) -> Any:
    """Read and parse a UTF-8 JSON file."""
    return json.loads(path.read_text(encoding="utf-8"))


def write_github_output(path: Path, values: Mapping[str, str]) -> None:
    """Append sanitized single-line key=value pairs to a GITHUB_OUTPUT file."""
    lines: list[str] = []
    for key, raw_value in values.items():
        clean_key = str(key).replace("\r", "").replace("\n", "").strip()
        clean_val = str(raw_value).replace("\r", " ").replace("\n", " ").strip()
        lines.append(f"{clean_key}={clean_val}\n")
    with path.open("a", encoding="utf-8") as fh:
        fh.writelines(lines)
