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
    public ApprovalPolicy(string? allowSelfApprovalText, string? sensitivePathsText)
    {
        // Exactly `true`, case-sensitive (orchestrate.py:247; B-ORCH-002).
        AllowSelfApproval = string.Equals(allowSelfApprovalText, "true", StringComparison.Ordinal);
        SensitivePaths = new SensitivePaths(sensitivePathsText);
    }

    public bool AllowSelfApproval { get; }

    public SensitivePaths SensitivePaths { get; }

    /// <summary>
    /// Approval of a plan, in the order of approve() (orchestrate.py:470-535). Each refusal stops the rest. Returns
    /// <see cref="ApprovalDecision.Refused"/> with the reason, or the accepted transition.
    /// </summary>
    public ApprovalDecision Evaluate(ApprovalFacts facts)
    {
        // Only a request awaiting approval (orchestrate.py:471-473).
        if (!facts.SpecReviewPresent)
        {
            return ApprovalDecision.Refused(ApprovalRefusal.NotAwaitingApproval);
        }

        // DR-014: two people per change, unless the engine allows self-approval (orchestrate.py:476-483).
        if (!AllowSelfApproval)
        {
            if (string.IsNullOrEmpty(facts.Requester))
            {
                return ApprovalDecision.Refused(ApprovalRefusal.RequesterUnknown);
            }

            if (string.Equals(facts.Requester.ToLowerInvariant(), facts.Sender.ToLowerInvariant(), StringComparison.Ordinal))
            {
                return ApprovalDecision.Refused(ApprovalRefusal.SelfApproval);
            }
        }

        // DR-015: an open plan PR, a trusted Planner result, and that result ready for review (orchestrate.py:485-495).
        if (!facts.PlanPrOpen)
        {
            return ApprovalDecision.Refused(ApprovalRefusal.NoPlanPullRequest);
        }

        if (facts.Plan is null)
        {
            return ApprovalDecision.Refused(ApprovalRefusal.NoPlannerResult);
        }

        if (facts.Plan.Status != AgentStatus.ReadyForReview)
        {
            return ApprovalDecision.Refused(ApprovalRefusal.PlanNotReadyForReview);
        }

        // DR-016: sensitive paths need admin or maintain. Fails closed when the paths cannot be read (orchestrate.py:497-511).
        if (SensitivePaths.IsConfigured)
        {
            if (facts.Plan.DeclaredPaths is null || facts.ChangedPaths is null)
            {
                return ApprovalDecision.Refused(ApprovalRefusal.PlanPathsUnreadable);
            }

            var hits = SensitivePaths
                .Hits(facts.Plan.DeclaredPaths.Concat(facts.ChangedPaths))
                .Distinct(StringComparer.Ordinal)
                .OrderBy(p => p, StringComparer.Ordinal)
                .ToList();
            if (hits.Count > 0 && !IsAdminOrMaintain(facts.ApproverRole))
            {
                return ApprovalDecision.Refused(ApprovalRefusal.SensitiveNeedsAdminOrMaintain, hits);
            }
        }

        // DR-017: the Coder's whole scope is the declared paths; none usable means no approval (orchestrate.py:513-522).
        var declared = facts.Plan.DeclaredPaths ?? [];
        if (!declared.Any(p => p.Trim().Length > 0))
        {
            return ApprovalDecision.Refused(ApprovalRefusal.NoDeclaredPaths);
        }

        // DR-018: infrastructure tasks refuse approval (orchestrate.py:524-530).
        if (TaskCount.IsPositive(facts.Plan.InfraTasks))
        {
            return ApprovalDecision.Refused(ApprovalRefusal.InfrastructureTasks);
        }

        // DR-019: spec-review is removed; the Coder runs when there are application tasks (orchestrate.py:531-535).
        return TaskCount.IsPositive(facts.Plan.AppTasks)
            ? ApprovalDecision.Accepted(Transition.Send(Stage.Coder, ResultThread.PlanPullRequest, StateEffect.Remove(StateLabel.SpecReview)))
            : ApprovalDecision.Accepted(Transition.Block(Reason.NoApplicationTasks));
    }

    private static bool IsAdminOrMaintain(string role) =>
        string.Equals(role.Trim(), "admin", StringComparison.Ordinal)
        || string.Equals(role.Trim(), "maintain", StringComparison.Ordinal);
}
