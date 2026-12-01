using System.Collections.Generic;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Paths;

/// <summary>The decision and the files that caused a block (for the comment).</summary>
public sealed record ReviewDecision(Transition Next, IReadOnlyList<string> Files)
{
    public static ReviewDecision Blocked(Reason reason, IReadOnlyList<string> files) => new(Transition.Block(reason), files);
}
