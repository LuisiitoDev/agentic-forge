"""Orchestrator comment text, translated from Requests/TransitionTexts.cs:19-104."""

import re
import unicodedata
from datetime import timedelta

from agentic_forge.application.requests.apply_context import ApplyContext
from agentic_forge.domain.workflow.reason import Reason

MARKER = "<!-- forge:orchestrator -->"
QUESTIONS = f"{MARKER}\n**Questions above.** Answer them in a comment, then add the label `clarified` to continue."
_TOKEN = re.compile(r"^[a-z0-9_-]+$")
_URL = re.compile(r"^https://[A-Za-z0-9._~:/?#@&=%+-]+$")


def is_marked(body: str) -> bool:
    """Check the marker prefix ordinally, per TransitionTexts.cs:28."""

    return body.startswith(MARKER + "\n")


def word(value: str | None) -> str:
    """Validate a comment token, per TransitionTexts.cs:78-79, 100-101."""

    if value is not None and 0 < _utf16_length(value) <= 40 and _TOKEN.match(value):
        return value
    return "unknown"


def valid_url(value: str | None) -> str | None:
    """Validate an HTTPS URL, per TransitionTexts.cs:82-83, 103-104."""

    if value is not None and 0 < _utf16_length(value) <= 300 and _URL.match(value):
        return value
    return None


def listing(files: tuple[str, ...] | list[str] | None, limit: int) -> str:
    """List safe paths in source order, per TransitionTexts.cs:85-94."""

    if files is None:
        return ""
    kept: list[str] = []
    for file in files:
        if is_listable(file):
            kept.append(f"- `{file}`")
            if len(kept) == limit:
                break
    return "\n".join(kept)


def is_listable(file: str) -> bool:
    """Reject unsafe path text, per TransitionTexts.cs:97-98."""

    return (
        0 < _utf16_length(file) <= 300
        and "`" not in file
        and not any(unicodedata.category(char) == "Cc" for char in file)
    )


def blocked(reason: Reason, issue: int, context: ApplyContext) -> str:
    """Build a decision block comment, per TransitionTexts.cs:44-73."""

    agent = word(context.agent)
    if reason is Reason.RUN_ENDED:
        description = f"The `{agent}` run ended with `{word(context.conclusion)}`."
    elif reason is Reason.NO_RESULT:
        description = f"The `{agent}` run produced no result comment."
    elif reason is Reason.NO_PULL_REQUEST and agent == "planner":
        description = f"The planner reported a plan but no pull request exists for `forge/issue-{issue}`."
    elif reason is Reason.NO_PULL_REQUEST:
        description = f"No plan pull request exists for `forge/issue-{issue}`."
    elif reason is Reason.AGENT_BLOCKED:
        description = f"The `{agent}` agent reported that it is blocked. Its result comment explains why."
    elif reason is Reason.UNKNOWN_STATUS:
        description = f"The `{agent}` agent reported an unknown status `{word(context.status)}`."
    elif reason is Reason.NO_STAGE_TO_CONTINUE:
        description = f"The latest result is `{agent}/{word(context.status)}`, so there is no stage to continue from."
    elif reason is Reason.NO_PLAN_PULL_REQUEST_FOR_REVIEW:
        description = "There is no plan pull request to review."
    elif reason is Reason.FILES_UNREADABLE:
        description = "Could not list the files the implementation changed, so it is not reviewed."
    elif reason is Reason.PLAN_UNREADABLE:
        description = "Could not read the paths of the approved plan, so the implementation is not reviewed."
    elif reason is Reason.OUT_OF_SCOPE:
        description = (
            "The implementation changed files outside the paths the approved plan declares "
            "(`paths` of the Planner result):\n\n" + listing(context.files, 2**31 - 1)
        )
    elif reason is Reason.UNAPPROVED_SENSITIVE:
        description = (
            "The implementation changed sensitive paths that the approved plan did not declare, "
            "so no admin or maintain approver saw them. Replan with these paths and approve again:\n\n"
            + listing(context.files, 10)
        )
    else:
        description = "The request cannot continue."
    return _fail(description, context)


def run_not_started(agent: str, repository: str, issue: int, context: ApplyContext) -> str:
    """Build a missing-run block, per TransitionTexts.cs:35-36."""

    return _fail(
        f"The `{agent}` run did not start: no run titled `forge-{agent}-claude {repository}#{issue}` "
        "appeared after the dispatch.",
        context,
    )


def run_timed_out(agent: str, timeout: timedelta, context: ApplyContext) -> str:
    """Build a timeout block, per TransitionTexts.cs:39-40."""

    seconds = int(timeout.total_seconds())
    return _fail(f"The `{agent}` run did not finish within {seconds} seconds.", context)


def _fail(reason: str, context: ApplyContext) -> str:
    url = valid_url(context.run_url)
    link = f"See the orchestrator run: {url}\n\n" if url is not None else ""
    return (
        f"{MARKER}\n**Blocked.** {reason}\n\n{link}Fix the cause, then add the label `retry` "
        "to continue from the stage that stopped, or remove and add `forge` to start over."
    )


def _utf16_length(value: str) -> int:
    return len(value.encode("utf-16-le", "surrogatepass")) // 2
