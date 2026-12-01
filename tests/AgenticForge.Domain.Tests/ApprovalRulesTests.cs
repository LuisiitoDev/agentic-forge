using System.Collections.Generic;
using AgenticForge.Domain.Approval;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.Domain.Tests;

/// <summary>Approval policy (DR-010, DR-013 to DR-019; orchestrate.py:247-248, 372-393, 470-535).</summary>
public class ApprovalRulesTests
{
    private static readonly IReadOnlyList<string> Declared = ["src/app"];

    private static PlanFacts Plan(string app = "2", string infra = "0", IReadOnlyList<string>? declared = null, AgentStatus status = AgentStatus.ReadyForReview) =>
        new(status, app, infra, declared ?? Declared);

    /// <summary>A facts record that approves under the default policy; each test changes one thing.</summary>
    private static ApprovalFacts Facts(
        bool specReview = true,
        string requester = "alice",
        bool prOpen = true,
        PlanFacts? plan = null,
        bool planMissing = false,
        IReadOnlyList<string>? changed = null,
        bool changedUnreadable = false,
        string role = "write",
        string sender = "bob") =>
        new(sender, specReview, requester, prOpen, planMissing ? null : plan ?? Plan(), changedUnreadable ? null : changed ?? ["src/app/x.cs"], role);

    private static ApprovalPolicy Policy(string? allowSelf = null, string? sensitive = null) => new(allowSelf, sensitive);

    public static TheoryData<ApprovalFacts, ApprovalPolicy, ApprovalRefusal> RefusalRows()
    {
        var d = new TheoryData<ApprovalFacts, ApprovalPolicy, ApprovalRefusal>();

        // orchestrate.py:471-473; B-ORCH-068
        d.Add(Facts(specReview: false), Policy(), ApprovalRefusal.NotAwaitingApproval);

        // orchestrate.py:478-480; B-ORCH-069 (requester lookup failed: deny)
        d.Add(Facts(requester: ""), Policy(), ApprovalRefusal.RequesterUnknown);

        // orchestrate.py:481-483; B-ORCH-070 (Bob opened it, Bob approves; compared lower-cased)
        d.Add(Facts(requester: "Bob", sender: "bob"), Policy(), ApprovalRefusal.SelfApproval);

        // orchestrate.py:485-488; B-ORCH-072
        d.Add(Facts(prOpen: false), Policy(), ApprovalRefusal.NoPlanPullRequest);

        // orchestrate.py:490-492; B-ORCH-073
        d.Add(Facts(planMissing: true), Policy(), ApprovalRefusal.NoPlannerResult);

        // orchestrate.py:493-495; B-ORCH-074
        d.Add(Facts(plan: Plan(status: AgentStatus.ChangesRequested)), Policy(), ApprovalRefusal.PlanNotReadyForReview);

        // orchestrate.py:498-503; B-ORCH-075 (declared paths unreadable, sensitive set)
        d.Add(Facts(plan: new PlanFacts(AgentStatus.ReadyForReview, "2", "0", null)), Policy(sensitive: "infra/"), ApprovalRefusal.PlanPathsUnreadable);

        // orchestrate.py:498-503; B-ORCH-075 (PR files unreadable, sensitive set)
        d.Add(Facts(changedUnreadable: true), Policy(sensitive: "infra/"), ApprovalRefusal.PlanPathsUnreadable);

        // orchestrate.py:506-511; B-ORCH-076 (a write approver cannot approve a sensitive plan)
        d.Add(Facts(changed: ["infra/x.tf"], role: "write"), Policy(sensitive: "infra/"), ApprovalRefusal.SensitiveNeedsAdminOrMaintain);

        // orchestrate.py:506-511; B-ORCH-076 (unknown role is refused)
        d.Add(Facts(changed: ["infra/x.tf"], role: ""), Policy(sensitive: "infra/"), ApprovalRefusal.SensitiveNeedsAdminOrMaintain);

        // orchestrate.py:172-190, 506-511; B-ORCH-076 (case-insensitive: INFRA/ in config matches infra/x)
        d.Add(Facts(changed: ["infra/x.tf"], role: "write"), Policy(sensitive: "INFRA/"), ApprovalRefusal.SensitiveNeedsAdminOrMaintain);

        // orchestrate.py:519-521; B-ORCH-079 (no declared paths)
        d.Add(Facts(plan: Plan(declared: [])), Policy(), ApprovalRefusal.NoDeclaredPaths);

        // orchestrate.py:519-521; B-ORCH-079 (only blank entries)
        d.Add(Facts(plan: Plan(declared: [" ", ""])), Policy(), ApprovalRefusal.NoDeclaredPaths);

        // orchestrate.py:515-521; B-ORCH-050, B-ORCH-079 (unreadable list counts as none; sensitive unset)
        d.Add(Facts(plan: new PlanFacts(AgentStatus.ReadyForReview, "2", "0", null)), Policy(), ApprovalRefusal.NoDeclaredPaths);

        // orchestrate.py:526-530; B-ORCH-080 (infrastructure task refuses approval)
        d.Add(Facts(plan: Plan(infra: "2")), Policy(), ApprovalRefusal.InfrastructureTasks);

        return d;
    }

    [Theory]
    [MemberData(nameof(RefusalRows))]
    public void RefusesInTheOrchestratorsOrder(ApprovalFacts facts, ApprovalPolicy policy, ApprovalRefusal expected)
    {
        var decision = policy.Evaluate(facts);
        Assert.Equal(expected, decision.Refusal);
        Assert.True(decision.RemovesReadyForDev); // DR-010
    }

    public static TheoryData<ApprovalFacts, ApprovalPolicy, bool> AcceptRows()
    {
        var d = new TheoryData<ApprovalFacts, ApprovalPolicy, bool>();

        // orchestrate.py:470-535; B-ORCH-081, B-ORCH-082 (default policy, app tasks present)
        d.Add(Facts(), Policy(), true);

        // orchestrate.py:476; B-ORCH-071 (self-approval allowed by FORGE_ALLOW_SELF_APPROVAL=true)
        d.Add(Facts(requester: "bob", sender: "bob"), Policy(allowSelf: "true"), true);

        // orchestrate.py:498-511; B-ORCH-077 (sensitive plan approved by maintain)
        d.Add(Facts(changed: ["infra/x.tf"], role: "maintain"), Policy(sensitive: "infra/"), true);

        // orchestrate.py:498-511; B-ORCH-077 (sensitive plan approved by admin)
        d.Add(Facts(changed: ["infra/x.tf"], role: "admin"), Policy(sensitive: "infra/"), true);

        // orchestrate.py:505, 188; B-ORCH-078 (segment boundary: infra-docs is not infra)
        d.Add(Facts(changed: ["infra-docs/x.md"], role: "write"), Policy(sensitive: "infra"), true);

        // orchestrate.py:497-511; B-ORCH-078 (no sensitive configuration)
        d.Add(Facts(changed: ["infra/x.tf"], role: "write"), Policy(), true);

        // orchestrate.py:527-530; B-ORCH-031, B-ORCH-080 (a non-digit count reads as zero: the Python approves; see spec Q-1)
        d.Add(Facts(plan: Plan(infra: "1 task")), Policy(), true);

        return d;
    }

    [Theory]
    [MemberData(nameof(AcceptRows))]
    public void AcceptsWhenEveryGatePasses(ApprovalFacts facts, ApprovalPolicy policy, bool approved) =>
        Assert.Equal(approved, policy.Evaluate(facts).IsApproved);

    public static TheoryData<string, bool> AcceptedNextRows()
    {
        var d = new TheoryData<string, bool>();

        // orchestrate.py:531-533; B-ORCH-082 (app tasks present: Coder dispatched to the plan PR)
        d.Add("3", true);

        // orchestrate.py:534-535; B-ORCH-083 (app tasks zero: blocked)
        d.Add("0", false);

        // orchestrate.py:151-152; B-ORCH-031, B-ORCH-083 (a non-digit app count reads as zero)
        d.Add("x3", false);

        // orchestrate.py:151-152; B-ORCH-031 (an all-zero count is zero)
        d.Add("00", false);

        // orchestrate.py:151-152; B-ORCH-031 (a missing count is zero)
        d.Add("", false);
        return d;
    }

    [Theory]
    [MemberData(nameof(AcceptedNextRows))]
    public void AcceptedDispatchesTheCoderOnlyWithApplicationTasks(string appTasks, bool coderDispatched)
    {
        var decision = Policy().Evaluate(Facts(plan: Plan(app: appTasks)));
        Assert.True(decision.IsApproved);
        var next = decision.Next;
        if (coderDispatched)
        {
            Assert.Equal(
                new Transition
                {
                    Outcome = Outcome.Dispatch,
                    Dispatch = Stage.Coder,
                    Thread = ResultThread.PlanPullRequest,
                    State = StateEffect.Remove(StateLabel.SpecReview),
                },
                next);
        }
        else
        {
            Assert.Equal(Outcome.Blocked, next!.Outcome);
            Assert.Equal(Reason.NoApplicationTasks, next.Reason);
        }
    }

    [Fact]
    public void RefusedExposesTheSensitivePathsThatCausedIt() =>
        // orchestrate.py:508-510; B-ORCH-076 (the listing shown in the refusal)
        Assert.Equal(
            ["infra/x.tf"],
            Policy(sensitive: "infra/").Evaluate(Facts(changed: ["infra/x.tf"], role: "write")).SensitivePaths);

    // ---- DR-013: the authorised human writer (orchestrate.py:372-393)

    public static TheoryData<string, string?, string?, bool> WriterRows()
    {
        var d = new TheoryData<string, string?, string?, bool>();

        // orchestrate.py:390-391; B-ORCH-045
        d.Add("bob", "User", "write", true);
        d.Add("bob", "User", "admin", true);

        // orchestrate.py:392-393; B-ORCH-046 (read, triage, maintain are not write access)
        d.Add("bob", "User", "read", false);
        d.Add("bob", "User", "maintain", false);

        // orchestrate.py:382-383; B-ORCH-043 (a bot is not a human, whatever its permission)
        d.Add("forge[bot]", "Bot", "write", false);

        // orchestrate.py:378-381; B-ORCH-042 (type lookup failed)
        d.Add("bob", null, "write", false);

        // orchestrate.py:386-389; B-ORCH-044 (permission lookup failed)
        d.Add("bob", "User", null, false);

        // orchestrate.py:374-376; B-ORCH-041 (no sender)
        d.Add("", "User", "write", false);

        // orchestrate.py:382; the type is compared exactly (case-sensitive)
        d.Add("bob", "user", "write", false);

        // orchestrate.py:378, 386 (jq output is stripped)
        d.Add("bob", " User\n", " write\n", true);
        return d;
    }

    [Theory]
    [MemberData(nameof(WriterRows))]
    public void HumanWriterNeedsAHumanWithWriteAccess(string login, string? type, string? permission, bool allowed) =>
        Assert.Equal(allowed, HumanWriter.IsAuthorised(new WriterFacts(login, type, permission)));

    // ---- DR-014: the self-approval flag is exactly `true` (orchestrate.py:247; B-ORCH-002)

    public static TheoryData<string?, bool> FlagRows()
    {
        var d = new TheoryData<string?, bool>();
        d.Add("true", true);
        d.Add("True", false);
        d.Add("1", false);
        d.Add("", false);
        d.Add(null, false);
        d.Add(" true", false);
        return d;
    }

    [Theory]
    [MemberData(nameof(FlagRows))]
    public void SelfApprovalFlagIsExactlyTrue(string? text, bool allowed) =>
        Assert.Equal(allowed, Policy(allowSelf: text).AllowSelfApproval);

    [Fact]
    public void SelfApprovalIsRefusedWhenTheFlagIsTrueButNotExactly() =>
        // orchestrate.py:247, 476-483; B-ORCH-002 (True is not true: still refused)
        Assert.Equal(
            ApprovalRefusal.SelfApproval,
            Policy(allowSelf: "True").Evaluate(Facts(requester: "bob", sender: "bob")).Refusal);

    // ---- DR-018: a task count is read only when it is a digit string (orchestrate.py:151-152)

    public static TheoryData<string?, bool> CountRows()
    {
        var d = new TheoryData<string?, bool>();
        d.Add("0", false);
        d.Add("1", true);
        d.Add("10", true);
        d.Add("00", false);
        d.Add("", false);
        d.Add(null, false);
        d.Add("1 ", false);
        d.Add("x", false);
        return d;
    }

    [Theory]
    [MemberData(nameof(CountRows))]
    public void TaskCountIsPositiveOnlyForADigitStringAboveZero(string? text, bool positive) =>
        Assert.Equal(positive, TaskCount.IsPositive(text));
}
