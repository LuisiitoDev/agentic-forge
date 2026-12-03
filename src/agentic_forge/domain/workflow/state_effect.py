"""State-label effects from Workflow/StateEffect.cs:5-14."""

from dataclasses import dataclass

from agentic_forge.domain.workflow.state_effect_kind import StateEffectKind
from agentic_forge.domain.workflow.state_label import StateLabel


@dataclass(frozen=True)
class StateEffect:
    """One operation on state labels, following StateEffect.cs:5-14."""

    kind: StateEffectKind
    label: StateLabel | None = None

    @classmethod
    def keep(cls) -> "StateEffect":
        """Leave state labels unchanged, as StateEffect.cs:7-8 specifies."""
        return cls(StateEffectKind.KEEP)

    @classmethod
    def clear(cls) -> "StateEffect":
        """Clear state labels, as StateEffect.cs:10-11 specifies."""
        return cls(StateEffectKind.CLEAR)

    @classmethod
    def set_(cls, label: StateLabel) -> "StateEffect":
        """Set one state label, as StateEffect.cs:13 specifies."""
        return cls(StateEffectKind.SET, label)

    @classmethod
    def remove(cls, label: StateLabel) -> "StateEffect":
        """Remove one state label, as StateEffect.cs:14 specifies."""
        return cls(StateEffectKind.REMOVE, label)
