namespace AgenticForge.Application.Requests;

/// <summary>
/// Why the plan commit binding of ADR-0047 decision 7 refused an approval or a review the policy would have honoured.
/// An approval needs the head to equal the plan commit and only uses the first two values. A review also accepts a head that
/// descends from the plan commit through engine commits only, and uses the rest as well.
/// </summary>
public enum PlanBindingRefusal
{
    /// <summary>The plan pull request head is not the commit the Planner result names (or the head is unknown): the plan changed after it was posted.</summary>
    PlanCommitMismatch,

    /// <summary>The line under the heading starts `Plan commit:` but is not exactly 40 hex characters (fail closed).</summary>
    PlanCommitMalformed,

    /// <summary>Review only: the plan commit is not an ancestor of the plan pull request head (the branch was rewritten or replaced).</summary>
    NotDescendant,

    /// <summary>Review only: a commit after the plan commit was made by an identity other than the engine's.</summary>
    CommitsByOthers,

    /// <summary>Review only: the history between the plan commit and the head could not be read (fail closed).</summary>
    HistoryUnreadable,
}
