namespace AgenticForge.Application.Requests;

/// <summary>What <see cref="PublishChanges"/> decided.</summary>
public enum PublishChangesVerdict
{
    /// <summary>The changes were pushed; the comment is posted with the plan commit line (Planner) and the risky files.</summary>
    Published,

    /// <summary>Nothing was pushed (no patch, a status that blocks, a refusal of the result or of the changes); the comment is still posted.</summary>
    NotPublished,

    /// <summary>The delivery job fails with <see cref="PublishChangesOutcome.Failure"/>; nothing is pushed and nothing is posted (deliver.py <c>Refused</c>).</summary>
    Failed,
}
