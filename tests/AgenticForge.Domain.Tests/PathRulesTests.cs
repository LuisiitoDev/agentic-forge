using System.Collections.Generic;
using AgenticForge.Domain.Paths;
using AgenticForge.Domain.Workflow;
using Xunit;

namespace AgenticForge.Domain.Tests;

/// <summary>Path forms, scope, sensitive matching and the review gate (DR-020 to DR-025).</summary>
public class PathRulesTests
{
    // ---- DR-020: the two normalised forms

    public static TheoryData<string, string, string> FormRows()
    {
        var d = new TheoryData<string, string, string>();

        // orchestrate.py:213-217 (scope) and 160-169 (sensitive); B-ORCH-032, B-ORCH-034
        d.Add("./a/b", "a/b", "a/b");
        d.Add("/a/b", "a/b", "a/b");
        d.Add("a/b/", "a/b", "a/b");
        d.Add("A/B", "A/B", "a/b");
        d.Add("././A/b", "./A/b", "./a/b");
        d.Add(".hidden", ".hidden", ".hidden");
        d.Add("file..txt", "file..txt", "file..txt");
        d.Add("", "", "");

        // orchestrate.py:213-217 trims for scope; 160-169 does not trim for sensitive (spec Q-2)
        d.Add("  a/b/  ", "a/b", "  a/b/  ");
        return d;
    }

    [Theory]
    [MemberData(nameof(FormRows))]
    public void FormsMatchTheOrchestratorsNormalisers(string raw, string scope, string folded)
    {
        var path = new RepoPath(raw);
        Assert.Equal(scope, path.ScopeForm);
        Assert.Equal(folded, path.FoldedForm);
    }

    // ---- DR-023: the scope check (orchestrate.py:193-210)

    public static TheoryData<string[], string[], string[]> ScopeRows()
    {
        var d = new TheoryData<string[], string[], string[]>();

        // orchestrate.py:207; B-ORCH-035 (inside an approved path)
        d.Add(["src/app"], ["src/app/x.cs"], []);

        // orchestrate.py:207; B-ORCH-035 (segment prefix: src/application is not under src/app)
        d.Add(["src/app"], ["src/application/x.cs"], ["src/application/x.cs"]);

        // orchestrate.py:207; B-ORCH-035 (case-sensitive: git paths are)
        d.Add(["src/app"], ["SRC/app/x.cs"], ["SRC/app/x.cs"]);

        // orchestrate.py:213-217, 198; B-ORCH-034, B-ORCH-035 (approved entry normalised: ./ and trailing /)
        d.Add(["./src/app/"], ["src/app/x"], []);

        // orchestrate.py:207; B-ORCH-035 (exact file equal to an approved path)
        d.Add(["src/app"], ["src/app"], []);

        // orchestrate.py:198-199; B-ORCH-035 (no approved paths: everything is outside)
        d.Add([], ["a"], ["a"]);

        // orchestrate.py:198; B-ORCH-035 (a blank approved entry is dropped)
        d.Add(["  "], ["a"], ["a"]);

        // orchestrate.py:205-206; B-ORCH-035 (the plan's own folder for this request)
        d.Add(["src"], [".forge/requests/12/plan.md"], []);

        // orchestrate.py:205; B-ORCH-035 (another request's folder is not this request's)
        d.Add(["src"], [".forge/requests/120/plan.md"], [".forge/requests/120/plan.md"]);

        // orchestrate.py:200-209; B-ORCH-035 (an empty path is a violation)
        d.Add(["src"], [""], [""]);

        // orchestrate.py:202-203; B-ORCH-035 (a `..` segment is always a violation)
        d.Add(["a"], ["a/../b"], ["a/../b"]);

        return d;
    }

    [Theory]
    [MemberData(nameof(ScopeRows))]
    public void ScopeChangedFilesMustBeInsideTheApprovedPaths(string[] approved, string[] changed, string[] violations) =>
        Assert.Equal(violations, PathScope.Of(approved, "12").Violations(changed));

    // ---- DR-022: sensitive matching (orchestrate.py:172-190)

    public static TheoryData<string, string[], string[]> HitRows()
    {
        var d = new TheoryData<string, string[], string[]>();

        // orchestrate.py:188-189; B-ORCH-033
        d.Add("infra/", ["infra/x"], ["infra/x"]);

        // orchestrate.py:188; B-ORCH-033 (whole segment: infra-docs is not infra)
        d.Add("infra/", ["infra-docs/x"], []);

        // orchestrate.py:184; B-ORCH-033 (case-insensitive)
        d.Add("INFRA/", ["infra/X"], ["infra/X"]);

        // orchestrate.py:176-179; B-ORCH-033 (comma and newline separated prefixes)
        d.Add("infra/a, src/b\nlib/", ["src/b/c", "lib"], ["src/b/c", "lib"]);

        // orchestrate.py:177; B-ORCH-033 (all whitespace removed from a prefix)
        d.Add(" in fra ", ["infra/x"], ["infra/x"]);

        // orchestrate.py:184-185; B-ORCH-032 (a leading ./ on the path is removed)
        d.Add("infra", ["./infra/x"], ["./infra/x"]);

        // orchestrate.py:165; B-ORCH-032 (a leading / on the path is removed)
        d.Add("infra", ["/infra/x"], ["/infra/x"]);

        // orchestrate.py:182-183; B-ORCH-033 (an empty path is skipped)
        d.Add("infra", [""], []);

        // orchestrate.py:184 (no trim on the path: a leading space escapes the match; spec Q-2)
        d.Add("infra", [" infra/x"], []);

        // orchestrate.py:176; B-ORCH-003 (no configuration: no hits)
        d.Add("", ["infra/x"], []);

        return d;
    }

    [Theory]
    [MemberData(nameof(HitRows))]
    public void SensitiveHitsMatchWholeSegmentsCaseInsensitively(string configured, string[] paths, string[] hits) =>
        Assert.Equal(hits, new SensitivePaths(configured).Hits(paths));

    // ---- DR-024: the post-Coder re-check (orchestrate.py:220-229)

    public static TheoryData<string[], string[], string[]> UnapprovedRows()
    {
        var d = new TheoryData<string[], string[], string[]>();

        // orchestrate.py:223-228; B-ORCH-036 (declared sensitive path covers the changed file)
        d.Add(["infra/"], ["infra/x"], []);

        // orchestrate.py:223-228; B-ORCH-036 (a declared non-sensitive path does not cover it)
        d.Add(["src/"], ["infra/x"], ["infra/x"]);

        // orchestrate.py:223-228; B-ORCH-036 (a declared directory above it covers it)
        d.Add(["infra"], ["infra/a/b"], []);

        // orchestrate.py:223-228; B-ORCH-036 (a narrower declared path does not cover a sibling)
        d.Add(["infra/a"], ["infra/b"], ["infra/b"]);

        // orchestrate.py:223; B-ORCH-036 (nothing declared)
        d.Add([], ["infra/x"], ["infra/x"]);
        return d;
    }

    [Theory]
    [MemberData(nameof(UnapprovedRows))]
    public void UnapprovedChangedSensitivePathsNeedADeclaredCover(string[] declared, string[] changed, string[] unapproved) =>
        Assert.Equal(unapproved, new SensitivePaths("infra/").Unapproved(changed, declared));

    // ---- DR-025: the review gate (orchestrate.py:430-456)

    public static TheoryData<string[]?, string[]?, string, string?, Outcome, Reason, string[]> ReviewRows()
    {
        var d = new TheoryData<string[]?, string[]?, string, string?, Outcome, Reason, string[]>();

        // orchestrate.py:431-435; B-ORCH-054 (the changed files cannot be listed)
        d.Add(null, ["src"], "12", null, Outcome.Blocked, Reason.FilesUnreadable, []);

        // orchestrate.py:437-440; B-ORCH-055 (the approved plan cannot be read)
        d.Add(["src/a.cs"], null, "12", null, Outcome.Blocked, Reason.PlanUnreadable, []);

        // orchestrate.py:441-446; B-ORCH-056 (out of scope: the files are listed)
        d.Add(["lib/x.cs"], ["src"], "12", null, Outcome.Blocked, Reason.OutOfScope, ["lib/x.cs"]);

        // orchestrate.py:441 before 449; the scope check comes before the sensitive re-check
        d.Add(["infra/x"], ["src"], "12", "infra/", Outcome.Blocked, Reason.OutOfScope, ["infra/x"]);

        // orchestrate.py:447-455; B-ORCH-057 (a sensitive file the plan did not declare)
        d.Add(["src/auth/x"], ["src/"], "12", "src/auth/", Outcome.Blocked, Reason.UnapprovedSensitive, ["src/auth/x"]);

        // orchestrate.py:447-456; B-ORCH-058 (the declared sensitive directory covers it)
        d.Add(["src/auth/x"], ["src/auth"], "12", "src/auth/", Outcome.Dispatch, Reason.None, []);

        // orchestrate.py:447-456; B-ORCH-058 (no sensitive configuration)
        d.Add(["src/a.cs"], ["src"], "12", null, Outcome.Dispatch, Reason.None, []);

        return d;
    }

    [Theory]
    [MemberData(nameof(ReviewRows))]
    public void ReviewGateChecksInOrderAndDispatchesOnlyWhenAllPass(
        string[]? changed, string[]? approved, string issue, string? sensitive, Outcome outcome, Reason reason, string[] files)
    {
        var decision = ReviewGate.Evaluate(new ReviewFacts(changed, approved, issue, new SensitivePaths(sensitive)));
        Assert.Equal(outcome, decision.Next.Outcome);
        Assert.Equal(reason, decision.Next.Reason);
        Assert.Equal(files, decision.Files);
        if (outcome == Outcome.Dispatch)
        {
            Assert.Equal(Stage.Reviewer, decision.Next.Dispatch);
            Assert.Equal(ResultThread.PlanPullRequest, decision.Next.Thread);
        }
    }
}
