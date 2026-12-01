using AgenticForge.Domain.Contracts;
using Xunit;

namespace AgenticForge.UnitTest;

/// <summary>Change set rules. The payload carries no agent, no issue and no scope: those come from the dispatch.</summary>
public class ChangeSetTests
{
    private const string Head = "\"schema\":\"agentic-forge/change-set/1\",\"contractVersion\":\"1.0\"";

    [Fact]
    public void A_change_set_naming_a_workflow_path_is_structurally_valid()
    {
        // A valid contract is not an authorisation (Principle XI). Refusing a .github path is validation's job, not this
        // contract's: the example "structurally-valid-but-refused" is accepted here and refused later.
        string json = "{" + Head + ",\"paths\":[\".github/workflows/ci.yml\"],\"patch\":\"\"}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate(json);
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Fact]
    public void A_change_set_with_no_change_has_empty_paths_and_an_empty_patch()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate("{" + Head + ",\"paths\":[],\"patch\":\"\"}");
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Fact]
    public void An_agent_named_in_the_payload_is_refused()
    {
        // The agent comes from the dispatch inputs, so a claim in the payload has no place in the contract.
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate("{" + Head + ",\"agent\":\"coder\",\"paths\":[],\"patch\":\"\"}");
        Assert.True(Fixtures.HasError(result, "/agent", "additionalProperties"), Fixtures.Describe(result));
    }

    [Fact]
    public void An_issue_named_in_the_payload_is_refused()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate("{" + Head + ",\"issue\":\"12\",\"paths\":[],\"patch\":\"\"}");
        Assert.True(Fixtures.HasError(result, "/issue", "additionalProperties"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_scope_smuggled_into_the_payload_is_refused()
    {
        // ADR-0030: the Coder's scope is the approved plan's paths, decided outside the agent's output.
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate("{" + Head + ",\"paths\":[\"src/a.cs\"],\"patch\":\"\",\"allowed\":[\"src/\"]}");
        Assert.True(Fixtures.HasError(result, "/allowed", "additionalProperties"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_missing_patch_is_a_missing_required_field()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate("{" + Head + ",\"paths\":[\"src/a.cs\"]}");
        Assert.True(Fixtures.HasError(result, string.Empty, "required"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_patch_that_is_null_is_a_wrong_type()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate("{" + Head + ",\"paths\":[],\"patch\":null}");
        Assert.True(Fixtures.HasError(result, "/patch", "type"), Fixtures.Describe(result));
    }

    [Fact]
    public void An_empty_path_entry_is_refused_where_the_python_reader_ignores_it()
    {
        // names.txt blank lines are ignored by validate_changes.py (B-VAL-004). The contract refuses them instead, and
        // plan.md records that difference for the owner.
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate("{" + Head + ",\"paths\":[\"src/a.cs\",\"\"],\"patch\":\"\"}");
        Assert.True(Fixtures.HasError(result, "/paths/1", "minLength"), Fixtures.Describe(result));
    }

    [Fact]
    public void An_unsupported_version_is_refused()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate("{\"schema\":\"agentic-forge/change-set/1\",\"contractVersion\":\"2.0\"}");
        ContractError only = Assert.Single(result.Errors);
        Assert.Equal("unsupported-version", only.Code);
    }

    [Fact]
    public void A_change_set_offered_to_the_result_contract_is_refused_by_its_schema_id()
    {
        string json = "{\"schema\":\"agentic-forge/agent-result/1\",\"contractVersion\":\"1.0\",\"paths\":[],\"patch\":\"\"}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate(json);
        Assert.True(Fixtures.HasError(result, "/schema", "const"), Fixtures.Describe(result));
    }

    [Fact]
    public void Paths_given_as_one_string_are_refused()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.Validate("{" + Head + ",\"paths\":\"src/a.cs\",\"patch\":\"\"}");
        Assert.True(Fixtures.HasError(result, "/paths", "type"), Fixtures.Describe(result));
    }
}
