namespace AgenticForge.Application.Requests;

/// <summary>Why the plan commit binding of ADR-0047 decision 7 refused an approval the policy would have honoured.</summary>
public enum PlanBindingRefusal
{
    /// <summary>The plan pull request head is not the commit the Planner result names (or the head is unknown): the plan changed after it was posted.</summary>
    PlanCommitMismatch,

    /// <summary>The line under the heading starts `Plan commit:` but is not exactly 40 hex characters (fail closed).</summary>
    PlanCommitMalformed,
}
