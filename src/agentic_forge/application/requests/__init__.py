"""Request decision use cases and their outcomes."""

from agentic_forge.application.requests import transition_texts
from agentic_forge.application.requests.agent_run_decision import AgentRunDecision
from agentic_forge.application.requests.apply_context import ApplyContext
from agentic_forge.application.requests.apply_kind import ApplyKind
from agentic_forge.application.requests.apply_outcome import ApplyOutcome
from agentic_forge.application.requests.apply_transition import ApplyTransition
from agentic_forge.application.requests.approval_outcome import ApprovalOutcome
from agentic_forge.application.requests.approval_verdict import ApprovalVerdict
from agentic_forge.application.requests.confirm_label_sender import ConfirmLabelSender
from agentic_forge.application.requests.decide_after_agent_run import DecideAfterAgentRun
from agentic_forge.application.requests.decide_approval import DecideApproval
from agentic_forge.application.requests.decide_human_event import DecideHumanEvent
from agentic_forge.application.requests.decide_review_start import DecideReviewStart
from agentic_forge.application.requests.determine_next_step import DetermineNextStep
from agentic_forge.application.requests.human_event import HumanEvent
from agentic_forge.application.requests.human_event_outcome import HumanEventOutcome
from agentic_forge.application.requests.human_event_verdict import HumanEventVerdict
from agentic_forge.application.requests.label_edits import LabelEdits
from agentic_forge.application.requests.label_sender_outcome import LabelSenderOutcome
from agentic_forge.application.requests.label_sender_refusal import LabelSenderRefusal
from agentic_forge.application.requests.next_step_decision import NextStepDecision
from agentic_forge.application.requests.plan_binding_refusal import PlanBindingRefusal
from agentic_forge.application.requests.plan_commit_claim import PlanCommitClaim
from agentic_forge.application.requests.review_start_outcome import ReviewStartOutcome
from agentic_forge.application.requests.review_start_verdict import ReviewStartVerdict

# Static TransitionTexts.cs functions are implemented in the snake-case module.
TransitionTexts = transition_texts

__all__ = [
    "ApprovalOutcome",
    "AgentRunDecision",
    "ApplyContext",
    "ApplyKind",
    "ApplyOutcome",
    "ApplyTransition",
    "LabelEdits",
    "TransitionTexts",
    "transition_texts",
    "ApprovalVerdict",
    "PlanBindingRefusal",
    "PlanCommitClaim",
    "ReviewStartOutcome",
    "ReviewStartVerdict",
    "DecideApproval",
    "DecideAfterAgentRun",
    "DecideHumanEvent",
    "DecideReviewStart",
    "DetermineNextStep",
    "ConfirmLabelSender",
    "HumanEvent",
    "HumanEventOutcome",
    "HumanEventVerdict",
    "LabelSenderOutcome",
    "LabelSenderRefusal",
    "NextStepDecision",
]
