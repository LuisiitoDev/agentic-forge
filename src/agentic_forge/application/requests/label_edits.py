"""Per-call label snapshot and edits, from Requests/LabelEdits.cs:13-89."""

from agentic_forge.application.ports.github_writer import GitHubWriter
from agentic_forge.application.ports.request_ref import RequestRef
from agentic_forge.domain.workflow.state_effect import StateEffect
from agentic_forge.domain.workflow.state_effect_kind import StateEffectKind
from agentic_forge.domain.workflow.state_label import StateLabel
from agentic_forge.domain.workflow.state_labels import name


class LabelEdits:
    """Apply label writes against a private snapshot, per LabelEdits.cs:21-26."""

    def __init__(self, writer: GitHubWriter, request: RequestRef, present: set[str] | frozenset[str]) -> None:
        self._writer = writer
        self._request = request
        self._present = set(present)
        self.added: list[str] = []
        self.removed: list[str] = []

    def has(self, label: str) -> bool:
        return label in self._present

    def add(self, label: str) -> None:
        if label in self._present:
            return
        self._writer.add_label(self._request, label)
        self._present.add(label)
        self.added.append(label)

    def remove(self, label: str) -> None:
        if label not in self._present:
            return
        self._writer.remove_label(self._request, label)
        self._present.remove(label)
        self.removed.append(label)

    def apply(self, effect: StateEffect) -> None:
        """Apply the state effect in enum order, per LabelEdits.cs:63-87."""

        if effect.kind is StateEffectKind.CLEAR:
            self._remove_all_except(None)
        elif effect.kind is StateEffectKind.SET:
            self._remove_all_except(effect.label)
            if effect.label is None:
                raise RuntimeError("Nullable object must have a value.")
            self.add(name(effect.label))
        elif effect.kind is StateEffectKind.REMOVE:
            if effect.label is None:
                raise RuntimeError("Nullable object must have a value.")
            self.remove(name(effect.label))

    def _remove_all_except(self, keep: StateLabel | None) -> None:
        for label in StateLabel:
            if label is not keep:
                self.remove(name(label))
