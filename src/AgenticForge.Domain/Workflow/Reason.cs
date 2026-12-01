namespace AgenticForge.Domain.Workflow;

/// <summary>Why a decision ignored, held or blocked a request. Codes, not text: the messages belong to Application.</summary>
public enum Reason
{
    None,

    // Stage results (DR-001 to DR-005)
    RunEnded,
    NoResult,
    NoPullRequest,
    AgentBlocked,
    UnknownStatus,
    NoStageToContinue,
    NoPlanPullRequestForReview,
    NotBlocked,

    // Human events and start/resume (DR-007 to DR-009)
    NotAHumanEvent,
    LabelNotConfirmed,
    SenderNotAuthorised,
    ForgeLabelGone,
    InProgress,
    NotWaitingForClarification,

    // Review gate (DR-023 to DR-025)
    FilesUnreadable,
    PlanUnreadable,
    OutOfScope,
    UnapprovedSensitive,

    // Accepted approval (DR-019)
    NoApplicationTasks,
}
