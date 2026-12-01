using AgenticForge.Domain.Contracts;
using Xunit;

namespace AgenticForge.UnitTest;

/// <summary>Agent result rules, one per test, each with the payload that isolates it.</summary>
public class AgentResultTests
{
    private const string Head = "\"schema\":\"agentic-forge/agent-result/1\",\"contractVersion\":\"1.0\"";

    public static TheoryData<string, string> ValidRoleStatusPairs() => new()
    {
        { "ba", "complete" },
        { "ba", "needs-clarification" },
        { "ba", "blocked" },
        { "planner", "ready-for-review" },
        { "planner", "needs-clarification" },
        { "planner", "blocked" },
        { "coder", "ready-for-review" },
        { "coder", "blocked" },
        { "reviewer", "pass" },
        { "reviewer", "changes-requested" },
        { "reviewer", "blocked" },
    };

    public static TheoryData<string, string> StatusOfAnotherRole() => new()
    {
        { "ba", "pass" },
        { "ba", "ready-for-review" },
        { "planner", "complete" },
        { "planner", "pass" },
        { "coder", "needs-clarification" },
        { "coder", "complete" },
        { "reviewer", "complete" },
        { "reviewer", "ready-for-review" },
        { "reviewer", "approved" },
    };

    [Theory]
    [MemberData(nameof(ValidRoleStatusPairs))]
    public void Every_role_accepts_each_of_its_own_statuses(string agent, string status)
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(Minimal(agent, status));
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Theory]
    [MemberData(nameof(StatusOfAnotherRole))]
    public void A_role_refuses_a_status_that_is_not_its_own(string agent, string status)
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(Minimal(agent, status));
        Assert.True(Fixtures.HasError(result, "/status", "enum"), Fixtures.Describe(result));
    }

    [Fact]
    public void An_unknown_role_is_refused()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(Minimal("infra", "ready-for-review"));
        Assert.True(Fixtures.HasError(result, "/agent", "enum"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_missing_status_is_a_missing_required_field()
    {
        string json = "{" + Head + ",\"agent\":\"ba\",\"type\":\"bug\",\"body\":\"no yaml\"}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, string.Empty, "required"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_planner_without_tasks_is_refused()
    {
        string json = "{" + Head + ",\"agent\":\"planner\",\"status\":\"ready-for-review\",\"body\":\"x\",\"type\":\"feature\","
            + "\"plan_dir\":\".forge/requests/12/\",\"paths\":[\"a\"]}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, string.Empty, "required"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_planner_tasks_block_needs_an_application_count()
    {
        string json = "{" + Head + ",\"agent\":\"planner\",\"status\":\"ready-for-review\",\"body\":\"x\",\"type\":\"feature\","
            + "\"plan_dir\":\".forge/requests/12/\",\"tasks\":{\"infra\":2},\"paths\":[\"a\"]}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, "/tasks", "required"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_ready_plan_with_no_paths_is_refused()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(PlannerWithPaths("ready-for-review", "[]"));
        Assert.True(Fixtures.HasError(result, "/paths", "minItems"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_plan_that_is_not_ready_may_list_no_paths()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(PlannerWithPaths("needs-clarification", "[]"));
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Fact]
    public void An_empty_path_entry_is_refused()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(PlannerWithPaths("ready-for-review", "[\"src/a.cs\",\"\"]"));
        Assert.True(Fixtures.HasError(result, "/paths/1", "minLength"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_path_that_is_only_spaces_is_refused()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(PlannerWithPaths("ready-for-review", "[\"   \"]"));
        Assert.True(Fixtures.HasError(result, "/paths/0", "pattern"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_paths_scalar_is_a_wrong_type()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(PlannerWithPaths("ready-for-review", "\"src/a\""));
        Assert.True(Fixtures.HasError(result, "/paths", "type"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_count_given_as_text_is_a_wrong_type()
    {
        string json = "{" + Head + ",\"agent\":\"planner\",\"status\":\"ready-for-review\",\"body\":\"x\",\"type\":\"feature\","
            + "\"plan_dir\":\".forge/requests/12/\",\"tasks\":{\"app\":\"x1\"},\"paths\":[\"a\"]}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, "/tasks/app", "type"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_plan_directory_that_escapes_the_request_folder_is_refused()
    {
        string json = "{" + Head + ",\"agent\":\"planner\",\"status\":\"ready-for-review\",\"body\":\"x\",\"type\":\"feature\","
            + "\"plan_dir\":\".forge/requests/../13/\",\"tasks\":{\"app\":1},\"paths\":[\"a\"]}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, "/plan_dir", "pattern"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_result_that_names_labels_is_refused_as_an_unexpected_field()
    {
        // Principle II: an agent reports a status and never names a label.
        string json = "{" + Head + ",\"agent\":\"ba\",\"status\":\"complete\",\"body\":\"x\",\"type\":\"feature\",\"labels\":[\"ready-for-dev\"]}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, "/labels", "additionalProperties"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_result_that_claims_approval_is_refused_as_an_unexpected_field()
    {
        // Principle I: a Reviewer verdict is advice; an approved flag in the payload is not a fact.
        string json = "{" + Head + ",\"agent\":\"reviewer\",\"status\":\"pass\",\"body\":\"x\",\"verdict\":\"pass\","
            + "\"build\":\"passed\",\"tests\":\"passed\",\"blocking\":0,\"advisory\":0,\"approved\":true}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, "/approved", "additionalProperties"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_result_that_chooses_a_destination_is_refused_as_an_unexpected_field()
    {
        // Principle II: target and issue come from dispatch inputs, never from an agent.
        string json = "{" + Head + ",\"agent\":\"ba\",\"status\":\"complete\",\"body\":\"x\",\"type\":\"feature\",\"target\":\"owner/repo\"}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, "/target", "additionalProperties"), Fixtures.Describe(result));
    }

    [Fact]
    public void An_unexpected_key_inside_tasks_is_refused()
    {
        string json = "{" + Head + ",\"agent\":\"planner\",\"status\":\"ready-for-review\",\"body\":\"x\",\"type\":\"feature\","
            + "\"plan_dir\":\".forge/requests/12/\",\"tasks\":{\"app\":1,\"owner\":\"infra\"},\"paths\":[\"a\"]}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, "/tasks/owner", "additionalProperties"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_reviewer_count_below_zero_is_refused()
    {
        string json = "{" + Head + ",\"agent\":\"reviewer\",\"status\":\"blocked\",\"body\":\"x\",\"verdict\":\"blocked\","
            + "\"build\":\"not-run\",\"tests\":\"not-run\",\"blocking\":-1,\"advisory\":0}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, "/blocking", "minimum"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_missing_body_is_refused()
    {
        string json = "{" + Head + ",\"agent\":\"ba\",\"status\":\"complete\",\"type\":\"feature\"}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, string.Empty, "required"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_duplicate_key_is_refused_rather_than_read_first_wins()
    {
        // The Python reader takes the first occurrence; the contract refuses the ambiguity.
        string json = "{" + Head + ",\"agent\":\"ba\",\"status\":\"complete\",\"status\":\"blocked\",\"body\":\"x\",\"type\":\"feature\"}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        ContractError only = Assert.Single(result.Errors);
        Assert.Equal("duplicate", only.Code);
        Assert.Equal("/status", only.Location);
    }

    [Theory]
    [InlineData("2.0")]
    [InlineData("1.1")]
    [InlineData("0.9")]
    public void An_unsupported_version_is_refused_and_nothing_else_is_judged(string version)
    {
        // No status, no body, no agent: the version is refused first, and only that reason is reported.
        string json = "{\"schema\":\"agentic-forge/agent-result/1\",\"contractVersion\":\"" + version + "\"}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        ContractError only = Assert.Single(result.Errors);
        Assert.Equal("unsupported-version", only.Code);
        Assert.Equal("/contractVersion", only.Location);
    }

    [Fact]
    public void A_numeric_version_is_refused_as_unsupported()
    {
        string json = "{\"schema\":\"agentic-forge/agent-result/1\",\"contractVersion\":1}";
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(json);
        Assert.True(Fixtures.HasError(result, "/contractVersion", "unsupported-version"), Fixtures.Describe(result));
    }

    [Fact]
    public void Text_that_is_not_json_is_refused()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate("## BA result: complete\n```yaml\nstatus: complete\n```");
        ContractError only = Assert.Single(result.Errors);
        Assert.Equal("invalid-json", only.Code);
    }

    [Fact]
    public void The_schema_id_names_the_contract_and_its_major_version()
    {
        Assert.Equal("agentic-forge/agent-result/1", AgenticForge.Domain.Contracts.Contracts.AgentResultV1.SchemaId);
        Assert.Equal("agentic-forge/change-set/1", AgenticForge.Domain.Contracts.Contracts.ChangeSetV1.SchemaId);
    }

    // D1 (specs/004-contracts-v1/plan.md): only the envelope, `status`, and a planner's `paths` and `tasks.app` are required.

    [Fact]
    public void A_ba_result_without_a_type_is_accepted()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(
            "{" + Head + ",\"agent\":\"ba\",\"status\":\"complete\",\"body\":\"x\"}");
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Fact]
    public void A_coder_result_without_counts_is_accepted()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(
            "{" + Head + ",\"agent\":\"coder\",\"status\":\"ready-for-review\",\"body\":\"x\"}");
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Fact]
    public void A_reviewer_result_with_only_status_and_body_is_accepted()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(
            "{" + Head + ",\"agent\":\"reviewer\",\"status\":\"pass\",\"body\":\"x\"}");
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Fact]
    public void A_planner_plan_without_a_type_or_plan_folder_is_accepted()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(
            "{" + Head + ",\"agent\":\"planner\",\"status\":\"ready-for-review\",\"body\":\"x\",\"tasks\":{\"app\":1},\"paths\":[\"src/a.cs\"]}");
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Fact]
    public void A_planner_without_paths_is_refused_as_a_missing_required_field()
    {
        ContractValidation result = AgenticForge.Domain.Contracts.Contracts.AgentResultV1.Validate(
            "{" + Head + ",\"agent\":\"planner\",\"status\":\"needs-clarification\",\"body\":\"x\",\"tasks\":{\"app\":1}}");
        Assert.True(Fixtures.HasError(result, string.Empty, "required"), Fixtures.Describe(result));
    }

    private static string Minimal(string agent, string status) => agent switch
    {
        "ba" => "{" + Head + ",\"agent\":\"ba\",\"status\":\"" + status + "\",\"body\":\"x\",\"type\":\"feature\"}",
        "planner" => PlannerWithPaths(status, "[\"src/a.cs\"]"),
        "coder" => "{" + Head + ",\"agent\":\"coder\",\"status\":\"" + status + "\",\"body\":\"x\",\"tasks_done\":[],"
            + "\"tasks_not_done\":[],\"build\":\"passed\",\"tests\":\"passed\"}",
        "reviewer" => "{" + Head + ",\"agent\":\"reviewer\",\"status\":\"" + status + "\",\"body\":\"x\",\"verdict\":\"pass\","
            + "\"build\":\"passed\",\"tests\":\"passed\",\"blocking\":0,\"advisory\":0}",
        _ => "{" + Head + ",\"agent\":\"" + agent + "\",\"status\":\"" + status + "\",\"body\":\"x\"}",
    };

    private static string PlannerWithPaths(string status, string paths) =>
        "{" + Head + ",\"agent\":\"planner\",\"status\":\"" + status + "\",\"body\":\"x\",\"type\":\"feature\","
        + "\"plan_dir\":\".forge/requests/12/\",\"tasks\":{\"app\":1},\"paths\":" + paths + "}";
}
