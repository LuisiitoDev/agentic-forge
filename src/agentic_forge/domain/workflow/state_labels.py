"""State label names and transformations from Workflow/StateLabels.cs:7-38."""

from collections.abc import Set as AbstractSet

from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_effect_kind import StateEffectKind
from agentic_forge.domain.workflow.state_label import StateLabel

IN_PROGRESS_AT_START: frozenset[StateLabel] = frozenset(
    {
        StateLabel.NEEDS_CLARIFICATION,
        StateLabel.PLANNING,
        StateLabel.SPEC_REVIEW,
        StateLabel.NEEDS_REVIEW,
    }
)


def name(label: StateLabel) -> str:
    """Return GitHub's name for a state label, as StateLabels.cs:11-18 specifies."""
    names = {
        StateLabel.NEEDS_CLARIFICATION: "needs-clarification",
        StateLabel.PLANNING: "planning",
        StateLabel.SPEC_REVIEW: "spec-review",
        StateLabel.NEEDS_REVIEW: "needs-review",
        StateLabel.BLOCKED: "blocked",
    }
    try:
        return names[label]
    except (KeyError, TypeError) as error:
        raise ValueError(f"unknown state label: {label!r}") from error


def after(present: AbstractSet[StateLabel], effect: StateEffect) -> frozenset[StateLabel]:
    """Return state labels after an effect, as StateLabels.cs:30-38 specifies."""
    if effect.kind is StateEffectKind.KEEP:
        return frozenset(present)
    if effect.kind is StateEffectKind.CLEAR:
        return frozenset()
    if effect.kind is StateEffectKind.SET:
        return frozenset({effect.label}) if effect.label is not None else frozenset(present)
    if effect.kind is StateEffectKind.REMOVE:
        return frozenset(label for label in present if label != effect.label)
    return frozenset(present)
