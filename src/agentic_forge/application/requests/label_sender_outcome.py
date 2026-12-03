"""Confirmation result, from Requests/LabelSenderOutcome.cs:4-18."""

from dataclasses import dataclass

from agentic_forge.application.requests.label_sender_refusal import LabelSenderRefusal


@dataclass(frozen=True)
class LabelSenderOutcome:
    """Whether the latest matching event confirms the sender, per LabelSenderOutcome.cs:11-18."""

    refusal: LabelSenderRefusal | None = None

    @property
    def is_confirmed(self) -> bool:
        """Return whether no refusal was recorded, per LabelSenderOutcome.cs:11."""
        return self.refusal is None


def confirmed() -> LabelSenderOutcome:
    """Create a confirmed outcome, per LabelSenderOutcome.cs:16."""
    return LabelSenderOutcome()


def refused(reason: LabelSenderRefusal) -> LabelSenderOutcome:
    """Create a refused outcome, per LabelSenderOutcome.cs:18."""
    return LabelSenderOutcome(reason)
