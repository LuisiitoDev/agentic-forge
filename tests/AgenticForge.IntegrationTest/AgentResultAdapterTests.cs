using System.Text.Json;
using AgenticForge.Domain.Contracts;
using AgenticForge.Infrastructure.AgentResults;
using Xunit;

namespace AgenticForge.IntegrationTest;

public sealed class AgentResultAdapterTests
{
    [Fact]
    public void ValidPlannerResultIsAcceptedAndKeepsTheMarkdownAfterTheFence()
    {
        const string markdown = "Plan summary";
        string comment = "## Planner result:\n```yaml\nstatus: ready-for-review\ntasks:\n  app: 2\npaths:\n  - src/app.cs\n  - tests/app.cs\n```\n" + markdown;

        AgentResultReading reading = AgentResultAdapter.Read("Planner", comment);

        Assert.False(reading.IsRefused);
        Assert.NotNull(reading.Json);
        using JsonDocument json = JsonDocument.Parse(reading.Json);
        Assert.Equal(markdown, json.RootElement.GetProperty("body").GetString());
        Assert.True(Contracts.AgentResultV1.Validate(reading.Json).IsValid);
    }

    [Fact]
    public void PlannerWithQuotedCountIsRefused()
    {
        AgentResultReading reading = AgentResultAdapter.Read(
            "Planner",
            "```yaml\nstatus: ready-for-review\ntasks:\n  app: \"3\"\npaths:\n  - src/app.cs\n```\nPlan");

        Assert.True(reading.IsRefused);
        Assert.Equal("count-not-integer", reading.RefusalCode);
    }

    [Fact]
    public void PlannerWithoutPathsUsesTheValidatorsMissingFieldCode()
    {
        const string comment = "```yaml\nstatus: ready-for-review\ntasks:\n  app: 2\n```\nPlan";
        AgentResultReading reading = AgentResultAdapter.Read("Planner", comment);
        const string equivalentPayload = "{\"schema\":\"agentic-forge/agent-result/1\",\"contractVersion\":\"1.0\",\"agent\":\"planner\",\"status\":\"ready-for-review\",\"body\":\"Plan\",\"tasks\":{\"app\":2}}";
        string validatorCode = Assert.Single(Contracts.AgentResultV1.Validate(equivalentPayload).Errors).Code;

        Assert.True(reading.IsRefused);
        Assert.Equal(validatorCode, reading.RefusalCode);
    }

    [Fact]
    public void ReviewerCountsAreAccepted()
    {
        AgentResultReading reading = AgentResultAdapter.Read(
            "Reviewer",
            "```yaml\nstatus: pass\nblocking: 0\nadvisory: 1\n```\nReview summary");

        Assert.False(reading.IsRefused);
        Assert.NotNull(reading.Json);
        Assert.True(Contracts.AgentResultV1.Validate(reading.Json).IsValid);
    }

    [Fact]
    public void UnknownRoleIsRefused()
    {
        AgentResultReading reading = AgentResultAdapter.Read("Bogus", "");

        Assert.True(reading.IsRefused);
        Assert.Equal("unknown-role", reading.RefusalCode);
    }

    [Fact]
    public void ScalarPathsValueIsUnreadable()
    {
        AgentResultReading reading = AgentResultAdapter.Read(
            "Planner",
            "```yaml\nstatus: ready-for-review\ntasks:\n  app: 2\npaths: src/a\n```\nPlan");

        Assert.True(reading.IsRefused);
        Assert.Equal("paths-unreadable", reading.RefusalCode);
    }
}
