using AgenticForge.Domain.Contracts;
using Xunit;

namespace AgenticForge.UnitTest;

/// <summary>
/// Every example under specs/004-contracts-v1/examples is run through its contract. The valid ones must pass, the
/// invalid ones must fail. Golden-derived names and their source cases are listed in specs/004-contracts-v1/plan.md.
/// </summary>
public class ExampleFixtureTests
{
    [Fact]
    public void Each_example_folder_has_fixtures()
    {
        Assert.NotEmpty(Fixtures.FileNames("agent-result", "valid"));
        Assert.NotEmpty(Fixtures.FileNames("agent-result", "invalid"));
        Assert.NotEmpty(Fixtures.FileNames("change-set", "valid"));
        Assert.NotEmpty(Fixtures.FileNames("change-set", "invalid"));
    }

    public static TheoryData<string> AgentResultValid() => Data("agent-result", "valid");

    public static TheoryData<string> AgentResultInvalid() => Data("agent-result", "invalid");

    public static TheoryData<string> ChangeSetValid() => Data("change-set", "valid");

    public static TheoryData<string> ChangeSetInvalid() => Data("change-set", "invalid");

    [Theory]
    [MemberData(nameof(AgentResultValid))]
    public void Valid_agent_results_are_accepted(string file)
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(Fixtures.Read("agent-result", "valid", file));
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Theory]
    [MemberData(nameof(AgentResultInvalid))]
    public void Invalid_agent_results_are_refused(string file)
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(Fixtures.Read("agent-result", "invalid", file));
        Assert.False(result.IsValid, $"{file} was accepted.");
        Assert.NotEmpty(result.Errors);
    }

    [Theory]
    [MemberData(nameof(ChangeSetValid))]
    public void Valid_change_sets_are_accepted(string file)
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate(Fixtures.Read("change-set", "valid", file));
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Theory]
    [MemberData(nameof(ChangeSetInvalid))]
    public void Invalid_change_sets_are_refused(string file)
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate(Fixtures.Read("change-set", "invalid", file));
        Assert.False(result.IsValid, $"{file} was accepted.");
        Assert.NotEmpty(result.Errors);
    }

    private static TheoryData<string> Data(string contract, string set)
    {
        TheoryData<string> data = new();
        foreach (string file in Fixtures.FileNames(contract, set))
        {
            data.Add(file);
        }

        return data;
    }
}
