using AgenticForge.Domain.Results;
using Xunit;

namespace AgenticForge.UnitTest;

/// <summary>ME-67: the Domain text rules of the canonical comment, with the values result_block.py gives.</summary>
public class ResultTextRulesTests
{
    public static TheoryData<string, string> UnsafeValues() => new()
    {
        { string.Empty, "is empty" },
        { " a", "starts or ends with whitespace" },
        { "a ", "starts or ends with whitespace" },
        { "-rf", "starts with '-'" },
        { "a\"b", "contains '\"'" },
        { "a'b", "contains \"'\"" },
        { "a#b", "contains '#'" },
        { "a,b", "contains ','" },
        { "a[b", "contains '['" },
        { "a]b", "contains ']'" },
        { "a\nb", "contains the control or invisible character U+000A" },
        { "a\u200bb", "contains the control or invisible character U+200B" },
        { "a\u00a0b", "contains the control or invisible character U+00A0" },
        { "a\u2028b", "contains the control or invisible character U+2028" },
        { "a\U000e0041b", "contains the control or invisible character U+E0041" },
    };

    [Theory]
    [MemberData(nameof(UnsafeValues))]
    public void An_unsafe_value_is_refused_with_the_python_reason(string value, string why) =>
        Assert.Equal(why, SafeValue.WhyUnsafe(value));

    [Fact]
    public void A_lone_surrogate_is_refused_as_a_control_character()
    {
        // Kept out of the theory data: the test runner does not carry a lone surrogate through its serialisation.
        Assert.Equal("contains the control or invisible character U+D800", SafeValue.WhyUnsafe("a" + (char)0xd800 + "b"));
    }

    [Theory]
    [InlineData("src/My App/a.cs")]
    [InlineData("a:b/c")]
    [InlineData("node_modules/@scope/x")]
    [InlineData("a-b/-c")]
    [InlineData("src/\u00fcn\u00ef.cs")]
    [InlineData("src/\U0001F600.cs")]
    [InlineData("a\\b")]
    public void An_ordinary_value_is_safe(string value) => Assert.Null(SafeValue.WhyUnsafe(value));

    [Fact]
    public void The_reason_quotes_the_value_as_python_repr_does()
    {
        Assert.Equal(["a value of 'paths' contains '\"': 'src/\"a\".cs'"], SafeValue.Reasons("paths", ["src/\"a\".cs", "ok"]));
        Assert.Equal(["a value of 'tasks_done' contains \"'\": \"it's,x\""], SafeValue.Reasons("tasks_done", ["it's,x"]));
    }

    [Fact]
    public void A_fence_closes_only_with_at_least_as_many_backticks_and_no_label()
    {
        string[] lines = ["````json", "{}", "```", "```md", "````  ", "after"];

        ResultFence fence = Assert.Single(ResultFences.Scan(lines)!);

        Assert.Equal("json", fence.Info);
        Assert.Equal(["{}", "```", "```md"], fence.Content);
        Assert.Equal(5, fence.After);
    }

    [Fact]
    public void An_unclosed_fence_is_null()
    {
        Assert.Null(ResultFences.Scan(["```json", "{}"]));
        Assert.Empty(ResultFences.Scan(["no fence", "~~~json", "  ```json"])!);
    }

    [Theory]
    [InlineData("Plan commit: abc", true)]
    [InlineData("  PLAN   Commit :x", true)]
    [InlineData("a\rplan commit: x", true)]
    [InlineData("Plan comm\u0131t: x", true)]
    [InlineData("Plan commit", false)]
    [InlineData("Planned commit: x", false)]
    [InlineData("see Plan commit: x", false)]
    public void The_plan_commit_line_is_found_as_python_finds_it(string text, bool expected) =>
        Assert.Equal(expected, PlanCommitLine.IsPresentIn(text));

    [Fact]
    public void The_heading_must_name_the_dispatched_role()
    {
        ResultLayout layout = ResultLayout.Split("## Coder result: blocked\n\n```json\n{}\n```\n", "planner");

        Assert.Equal(["the heading names the Coder role but the planner agent was dispatched"], layout.Reasons);
    }

    [Fact]
    public void The_body_is_what_follows_the_json_fence_trimmed()
    {
        ResultLayout layout = ResultLayout.Split("## BA result: complete\n\n```yaml\nx\n```\n```json\n{\"a\":1}\n```\n\n  text \n\n", "ba");

        Assert.True(layout.IsValid);
        Assert.Equal("{\"a\":1}", layout.JsonText);
        Assert.Equal("text", layout.Body);
        Assert.Equal("complete", layout.HeadingStatus);
    }

    [Fact]
    public void The_yaml_has_a_fixed_shape_and_skips_an_empty_paths_list()
    {
        YamlFacts facts = new("ready-for-review", "feature", ".forge/requests/7/", 2, null, ["src/a.cs", "docs/plan"], null, null, null, null, null);

        Assert.Equal(
            "status: ready-for-review\ntype: feature\nplan_dir: .forge/requests/7/\ntasks:\n  app: 2\npaths:\n  - src/a.cs\n  - docs/plan",
            ResultYaml.Write(facts));
        Assert.Equal("status: blocked\ntasks:\n  app: 0", ResultYaml.Write(new YamlFacts("blocked", null, null, 0, null, [], null, null, null, null, null)));
        Assert.Equal(
            "status: pass\nbuild: passed\ntests: passed\nverdict: pass\nblocking: 0\nadvisory: 2",
            ResultYaml.Write(new YamlFacts("pass", null, null, null, null, [], "passed", "passed", "pass", 0, 2)));
    }

    [Fact]
    public void The_comment_is_heading_yaml_json_then_the_body_when_there_is_one()
    {
        Assert.Equal(
            "## BA result: complete\n\n```yaml\nstatus: complete\n```\n\n```json\n{}\n```\n\nBody\n",
            CanonicalLayout.Assemble("## BA result: complete", "status: complete", "{}", "Body"));
        Assert.Equal(
            "## BA result: complete\n\n```yaml\nstatus: complete\n```\n\n```json\n{}\n```\n",
            CanonicalLayout.Assemble("## BA result: complete", "status: complete", "{}", string.Empty));
    }
}
