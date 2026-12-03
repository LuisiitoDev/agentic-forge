using AgenticForge.Domain.Results;
using Xunit;

namespace AgenticForge.UnitTest;

/// <summary>ME-78: the two text readers the delivery needs, with the values deliver.py and result_block.py give.</summary>
public class ResultStatusAndProtocolTests
{
    [Theory]
    [InlineData("## X result: a\n\n```yaml\nstatus: ready-for-review\n```\n", "ready-for-review")]
    [InlineData("## X result: a\n\n```yaml\nstatus:   \"blocked\"  # why\n```\n", "blocked")]
    [InlineData("## X result: a\n\n```yaml\nstatus: a#b\n```\n", "a#b")]
    [InlineData("## X result: a\n\n```yaml\nstatus: #only\n```\n", "#only")]
    [InlineData("## X result: a\n\n```yaml\npaths:\n  - a\n```\n", "")]
    [InlineData("## X result: a\n\n```json\nstatus: x\n```\n", "")]
    [InlineData("```yaml\nx: 1\n```\nstatus: late\n", "")]
    [InlineData("```yamlish\nstatus: first\n```\n", "first")]
    [InlineData("```yaml\nstatus: ok\u2028status: other\n```\n", "ok\u2028status: other")]
    [InlineData("", "")]
    public void TheStatusIsTheFirstYamlFencesStatusLine(string text, string expected) =>
        Assert.Equal(expected, ResultStatus.OfYaml(text));

    [Theory]
    [InlineData("## X result: a\n\n```json\n{}\n```\n", true)]
    [InlineData("## X result: a\n\n````JSON \n{}\n````\n", true)]
    [InlineData("## X result: a\n\n```json\n{}\n", true)]
    [InlineData("## X result: a\n\n```yaml\nstatus: a\n```\n\n```json\n{}\n```\n", false)]
    [InlineData("## X result: a\n\nno fences\n", false)]
    [InlineData("```json\n{}\n```\n", false)]
    [InlineData("## X result: a\n\n```jsonc\n{}\n```\n", false)]
    [InlineData("## X result: a\n\n``json\n", false)]
    public void TheProtocolIsJsonWhenTheFirstFenceAfterTheHeadingIsLabelledJson(string text, bool expected) =>
        Assert.Equal(expected, ResultProtocol.UsesJsonBlock(text));
}
