using System.Collections.Generic;

namespace AgenticForge.Domain.Workflow;

/// <summary>
/// Facts for <see cref="StageRules.Retry"/>: the state labels on the issue, the newest trusted result of any stage, whether the
/// plan PR exists and whether `ready-for-dev` is on the issue.
/// </summary>
public sealed record RetryFacts(
    IReadOnlySet<StateLabel> PresentStateLabels,
    TrustedResult? Newest,
    bool PlanPrExists,
    bool ReadyForDevPresent);
