using System;
using AgenticForge.Domain.Contracts;
using Xunit;

namespace AgenticForge.UnitTest;

/// <summary>The in-house validator: each keyword of the subset, and the refusal of anything outside it.</summary>
public class SchemaSubsetTests
{
    public static TheoryData<string> SchemasOutsideTheSubset() => new()
    {
        "{\"$ref\":\"#/$defs/x\"}",
        "{\"oneOf\":[{}]}",
        "{\"anyOf\":[{}]}",
        "{\"not\":{}}",
        "{\"else\":{}}",
        "{\"format\":\"email\"}",
        "{\"dependentRequired\":{}}",
        "{\"additionalProperties\":{\"type\":\"string\"}}",
        "{\"type\":\"any\"}",
        "{\"minLength\":-1}",
        "{\"required\":[1]}",
        "{\"pattern\":\"(\"}",
        "{\"properties\":{\"a\":{\"$ref\":\"#\"}}}",
        "{\"allOf\":[{\"oneOf\":[]}]}",
    };

    [Theory]
    [MemberData(nameof(SchemasOutsideTheSubset))]
    public void A_keyword_outside_the_subset_is_refused_not_ignored(string schema)
    {
        // An ignored constraint is a silently accepted payload. The schema is refused when it is read.
        Assert.Throws<InvalidOperationException>(() => SchemaSubset.Validate(schema, "{}"));
    }

    [Fact]
    public void A_shipped_schema_is_read_with_only_subset_keywords()
    {
        // Constructing the contracts runs the check on each embedded schema.
        Assert.NotNull(AgenticForge.Domain.Contracts.Contracts.AgentResultV1);
        Assert.NotNull(AgenticForge.Domain.Contracts.Contracts.ChangeSetV1);
    }

    [Fact]
    public void Annotations_have_no_effect()
    {
        ContractValidation result = SchemaSubset.Validate(
            "{\"$schema\":\"https://json-schema.org/draft/2020-12/schema\",\"title\":\"t\",\"description\":\"d\",\"$comment\":\"c\",\"type\":\"string\"}",
            "\"x\"");
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Fact]
    public void A_pattern_ends_at_the_end_of_the_input_so_a_trailing_newline_does_not_match()
    {
        // In .NET, $ also matches before a final newline. ECMA-262 does not, and the contract follows ECMA.
        const string Schema = "{\"type\":\"string\",\"pattern\":\"^[0-9]+$\"}";
        Assert.True(SchemaSubset.Validate(Schema, "\"12\"").IsValid);
        ContractValidation result = SchemaSubset.Validate(Schema, "\"12\\n\"");
        Assert.True(Fixtures.HasError(result, string.Empty, "pattern"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_dollar_inside_a_character_class_is_a_literal_dollar()
    {
        ContractValidation result = SchemaSubset.Validate("{\"type\":\"string\",\"pattern\":\"^[$]+$\"}", "\"$$\"");
        Assert.True(result.IsValid, Fixtures.Describe(result));
    }

    [Theory]
    [InlineData("3", true)]
    [InlineData("0", true)]
    [InlineData("3.0", false)]
    [InlineData("\"3\"", false)]
    [InlineData("-1", true)]
    public void Integer_accepts_only_integer_literals(string instance, bool expectValid)
    {
        ContractValidation result = SchemaSubset.Validate("{\"type\":\"integer\"}", instance);
        Assert.Equal(expectValid, result.IsValid);
    }

    [Fact]
    public void Min_length_counts_code_points_not_utf16_units()
    {
        // One emoji is one character and two UTF-16 units. ECMA-262 and JSON Schema count it as one.
        ContractValidation result = SchemaSubset.Validate("{\"type\":\"string\",\"minLength\":2}", "\"\\uD83D\\uDE00\"");
        Assert.True(Fixtures.HasError(result, string.Empty, "minLength"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_duplicate_key_is_reported_at_the_field()
    {
        ContractValidation result = SchemaSubset.Validate("{}", "{\"a\":1,\"a\":2}");
        Assert.True(Fixtures.HasError(result, "/a", "duplicate"), Fixtures.Describe(result));
    }

    [Fact]
    public void An_unexpected_field_pointer_escapes_slash_and_tilde()
    {
        const string Schema = "{\"type\":\"object\",\"additionalProperties\":false,\"properties\":{}}";
        ContractValidation result = SchemaSubset.Validate(Schema, "{\"a/b\":1,\"c~d\":2}");
        Assert.True(Fixtures.HasError(result, "/a~1b", "additionalProperties"), Fixtures.Describe(result));
        Assert.True(Fixtures.HasError(result, "/c~0d", "additionalProperties"), Fixtures.Describe(result));
    }

    [Fact]
    public void Then_applies_only_when_if_holds()
    {
        const string Schema = "{\"if\":{\"properties\":{\"k\":{\"const\":\"x\"}},\"required\":[\"k\"]},"
            + "\"then\":{\"required\":[\"v\"]}}";
        Assert.True(SchemaSubset.Validate(Schema, "{\"k\":\"y\"}").IsValid);
        Assert.True(SchemaSubset.Validate(Schema, "{\"k\":\"x\",\"v\":1}").IsValid);
        ContractValidation result = SchemaSubset.Validate(Schema, "{\"k\":\"x\"}");
        Assert.True(Fixtures.HasError(result, string.Empty, "required"), Fixtures.Describe(result));
    }

    [Fact]
    public void Every_allOf_branch_must_hold()
    {
        const string Schema = "{\"allOf\":[{\"required\":[\"a\"]},{\"required\":[\"b\"]}]}";
        ContractValidation result = SchemaSubset.Validate(Schema, "{\"a\":1}");
        Assert.True(Fixtures.HasError(result, string.Empty, "required"), Fixtures.Describe(result));
    }

    [Fact]
    public void Items_report_the_index_of_the_bad_element()
    {
        ContractValidation result = SchemaSubset.Validate("{\"type\":\"array\",\"items\":{\"type\":\"integer\"}}", "[1,\"x\"]");
        Assert.True(Fixtures.HasError(result, "/1", "type"), Fixtures.Describe(result));
    }

    [Fact]
    public void Min_items_counts_elements()
    {
        ContractValidation result = SchemaSubset.Validate("{\"type\":\"array\",\"minItems\":1}", "[]");
        Assert.True(Fixtures.HasError(result, string.Empty, "minItems"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_wrong_type_stops_the_checks_of_that_node()
    {
        ContractValidation result = SchemaSubset.Validate("{\"type\":\"object\",\"required\":[\"a\"]}", "[]");
        ContractError only = Assert.Single(result.Errors);
        Assert.Equal("type", only.Code);
    }

    [Fact]
    public void Const_compares_the_exact_value()
    {
        ContractValidation result = SchemaSubset.Validate("{\"const\":\"1.0\"}", "\"1.1\"");
        Assert.True(Fixtures.HasError(result, string.Empty, "const"), Fixtures.Describe(result));
    }

    [Fact]
    public void Enum_refuses_a_value_outside_the_list()
    {
        ContractValidation result = SchemaSubset.Validate("{\"enum\":[\"a\",\"b\"]}", "\"c\"");
        Assert.True(Fixtures.HasError(result, string.Empty, "enum"), Fixtures.Describe(result));
    }

    [Fact]
    public void Minimum_refuses_a_number_below_it()
    {
        ContractValidation result = SchemaSubset.Validate("{\"type\":\"integer\",\"minimum\":0}", "-1");
        Assert.True(Fixtures.HasError(result, string.Empty, "minimum"), Fixtures.Describe(result));
    }

    [Fact]
    public void A_pattern_matches_anywhere_unless_anchored()
    {
        // JSON Schema pattern is an unanchored search, as in ECMA-262.
        Assert.True(SchemaSubset.Validate("{\"pattern\":\"b\"}", "\"abc\"").IsValid);
        Assert.False(SchemaSubset.Validate("{\"pattern\":\"^b\"}", "\"abc\"").IsValid);
    }
}
