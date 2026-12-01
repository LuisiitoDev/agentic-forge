using System;
using System.Collections.Generic;
using System.Linq;
using AgenticForge.Domain.Paths;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Approval;

/// <summary>
/// Engine policy for approval: `FORGE_ALLOW_SELF_APPROVAL` and `FORGE_SENSITIVE_PATHS` (orchestrate.py:247-248). The
/// Application reads the environment; the policy holds only the values.
/// </summary>
public sealed class ApprovalPolicy
{
    /// <summary>
    /// The checks of approve(), in its order (orchestrate.py:470-535). Each refusal stops the rest. The plan checks come
    /// after the plan PR check, and the plan status check is first among them (see <see cref="PlanApprovalRule"/>).
    /// </summary>
    private static readonly ApprovalRule[] Rules =
    [
        new NotAwaitingApprovalRule(),
        new SelfApprovalRule(),
        new PlanPullRequestRule(),
        new PlanStatusRule(),
        new SensitiveApprovalRule(),
        new DeclaredPathsRule(),
        new InfrastructureTasksRule(),
    ];

    public ApprovalPolicy(string? allowSelfApprovalText, string? sensitivePathsText)
    {
        // Exactly `true`, case-sensitive (orchestrate.py:247; B-ORCH-002).
        AllowSelfApproval = string.Equals(allowSelfApprovalText, "true", StringComparison.Ordinal);
        SensitivePaths = new SensitivePaths(sensitivePathsText);
    }

    public bool AllowSelfApproval { get; }

    public SensitivePaths SensitivePaths { get; }

    /// <summary>
    /// Approval of a plan. Returns <see cref="ApprovalDecision.Refused"/> with the reason from the first check that refuses,
    /// or the accepted transition (DR-019).
    /// </summary>
    public ApprovalDecision Evaluate(ApprovalFacts facts) =>
        Rules.Select(rule => rule.Refusal(facts, this))
            .FirstOrDefault(refusal => refusal is not null)
        ?? Accept(facts.Plan);

    /// <summary>
    /// DR-019: spec-review is removed; the Coder runs when there are application tasks (orchestrate.py:531-535). A missing
    /// plan is refused here too; the plan checks above already refuse it, so this branch is defensive.
    /// </summary>
    private static ApprovalDecision Accept(PlanFacts? plan) =>
        plan is null
            ? ApprovalDecision.Refused(ApprovalRefusal.NoPlannerResult)
            : TaskCount.IsPositive(plan.AppTasks)
                ? ApprovalDecision.Accepted(Transition.Send(Stage.Coder, ResultThread.PlanPullRequest, StateEffect.Remove(StateLabel.SpecReview)))
                : ApprovalDecision.Accepted(Transition.Block(Reason.NoApplicationTasks));
}
