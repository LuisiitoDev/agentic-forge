using System.Collections.Generic;
using System.Linq;
using System.Text;
using AgenticForge.Domain.Changes;
using Xunit;

namespace AgenticForge.UnitTest;

/// <summary>Parity with validate_changes.py (test_claude_scripts.py ValidateTests, test_char_delivery.py ValidatorRows, ME-57).</summary>
public class ChangeValidatorTests
{
    private const string AnthropicKey = "sk-ant-AAAAAAAAAAAAAAAAAAAAAAAA";
    private static readonly string[] Src = ["src/a.txt"];

    private static byte[] Patch(params string[] lines) =>
        Encoding.UTF8.GetBytes("--- a/src/a.cs\n+++ b/src/a.cs\n@@ -1 +1 @@\n" + string.Join("\n", lines) + "\n");

    private static IReadOnlyList<string> Coder(string[] paths, string allowed, byte[]? patch = null) =>
        ChangeValidator.Validate("coder", "7", paths, allowed, patch);

    [Fact]
    public void Planner_inside_its_folder_is_accepted_and_another_issue_is_not()
    {
        string[] paths = [".forge/requests/7/plan.md"];
        Assert.Empty(ChangeValidator.Validate("planner", "7", paths));
        Assert.Equal(["outside .forge/requests/8/: .forge/requests/7/plan.md"], ChangeValidator.Validate("planner", "8", paths));
        Assert.Equal(["outside .forge/requests/7/: src/a.txt"], ChangeValidator.Validate("planner", "7", Src));
    }

    [Fact]
    public void Coder_prefixes_are_normalised_whole_segments()
    {
        Assert.Empty(Coder(Src, "src/"));
        Assert.Empty(Coder(Src, "./src/"));
        Assert.Empty(Coder(Src, "/src"));
        Assert.Empty(Coder(Src, "docs\n  src/  \n"));
        Assert.Empty(Coder(Src, "src/a.txt"));
        Assert.Equal(["outside the paths the approved plan declares: src/a.txt"], Coder(Src, string.Empty));
        Assert.Equal(["outside the paths the approved plan declares: src/a.txt"], Coder(Src, "docs/"));
        Assert.Equal(["outside the paths the approved plan declares: src/a.txt"], Coder(Src, "sr"));
        Assert.Equal(["outside the paths the approved plan declares: src/a.txt"], Coder(Src, "SRC/"));
        Assert.Equal(["outside the paths the approved plan declares: src/a.txt"], Coder(Src, null!));
    }

    [Fact]
    public void Allowed_is_split_as_python_does()
    {
        Assert.Empty(Coder(Src, "docs\rsrc"));
        Assert.Empty(Coder(Src, "docs\r\nsrc"));
        Assert.Empty(Coder(Src, "docs\u2028src"));
        Assert.Empty(Coder(Src, "\u001fsrc\u001f"));
    }

    [Theory]
    [InlineData(".github/workflows/w.yml", "touches .github: .github/workflows/w.yml")]
    [InlineData(".github", "touches .github: .github")]
    [InlineData(".forge/config.yml", "touches .forge: .forge/config.yml")]
    [InlineData(".forge/requests/7/plan.md", "touches .forge: .forge/requests/7/plan.md")]
    [InlineData(".forge", "touches .forge: .forge")]
    [InlineData("src/..hidden", "unsafe path: src/..hidden")]
    [InlineData("/src/a", "unsafe path: /src/a")]
    [InlineData("src\\a", "unsafe path: src\\a")]
    [InlineData("src/a\tb", "unsafe path: src/a\tb")]
    [InlineData("src/a\u007fb", "unsafe path: src/a\u007fb")]
    [InlineData(".git/config", "touches .git: .git/config")]
    [InlineData("src/x/.git/y", "touches .git: src/x/.git/y")]
    [InlineData(".git/.github/x", "touches .git: .git/.github/x")]
    [InlineData(".gitignore", "outside the paths the approved plan declares: .gitignore")]
    [InlineData(".github-x/a", "outside the paths the approved plan declares: .github-x/a")]
    public void A_path_is_refused_whatever_the_prefix(string path, string reason)
    {
        Assert.Equal([reason], Coder([path], "src/\n.github/\n.forge/"));
    }

    [Fact]
    public void Reviewer_ba_and_infra_may_not_change_files()
    {
        Assert.Equal(["reviewer may not change files: src/a.txt"], ChangeValidator.Validate("reviewer", "7", Src, "src/"));
        Assert.Equal(["ba may not change files: src/a.txt"], ChangeValidator.Validate("ba", "7", Src, "src/"));
        Assert.Equal(["infra may not change files: src/a.txt"], ChangeValidator.Validate("infra", "7", Src, "src/"));
    }

    [Fact]
    public void Only_a_numeric_issue_is_accepted()
    {
        foreach (string? issue in new string?[] { "x7", "", null, "7\n", "-7", "7 ", "٧" })
        {
            Assert.Equal(["bad issue"], ChangeValidator.Validate("coder", issue, Src, "src/"));
        }

        Assert.Empty(ChangeValidator.Validate("coder", "007", Src, "src/"));
    }

    [Fact]
    public void Limits_on_files_and_patch_size()
    {
        Assert.Equal(["too many changed files (501)"], Coder(Enumerable.Range(0, 501).Select(i => $"src/f{i}").ToArray(), "src/"));
        Assert.Empty(Coder(Enumerable.Range(0, 500).Select(i => $"src/f{i}").ToArray(), "src/"));
        Assert.Equal(["patch larger than 5 MiB"], Coder(["src/a"], "src/", new byte[(5 * 1024 * 1024) + 1]));
        Assert.Empty(Coder(["src/a"], "src/", new byte[5 * 1024 * 1024]));
    }

    [Fact]
    public void Unsafe_paths_count_toward_the_limit_and_empty_entries_do_not()
    {
        string[] valid = Enumerable.Range(0, 500).Select(i => $".forge/requests/12/f{i}.md").ToArray();
        Assert.Empty(ChangeValidator.Validate("planner", "12", Enumerable.Repeat(string.Empty, 600).Concat(valid)));
        Assert.Equal(
            ["too many changed files (501)"],
            ChangeValidator.Validate("planner", "12", Enumerable.Range(0, 501).Select(i => $".forge/requests/12/g{i}.md")));
        Assert.Equal(
            ["unsafe path: ../x", "too many changed files (501)"],
            ChangeValidator.Validate("planner", "12", valid.Append("../x").Append("")));
    }

    [Fact]
    public void A_symlink_or_a_submodule_is_refused()
    {
        foreach (string line in new[]
                 {
                     "new file mode 120000", "deleted file mode 160000", "new mode 120000", "old mode 160000",
                     "index 1a2b3c4..5d6e7f8 120000", "index abc.def 160000",
                 })
        {
            byte[] patch = Encoding.UTF8.GetBytes($"diff --git a/src/l b/src/l\n{line}\n--- /dev/null\n");
            Assert.Equal(["the change contains a symlink or a submodule"], Coder(["src/l"], "src/", patch));
        }

        foreach (string line in new[] { "new file mode 100644", "new file mode 120000 ", "x new file mode 120000", "index abc..def 100644", "new file mode 1200000" })
        {
            Assert.Empty(Coder(["src/l"], "src/", Encoding.UTF8.GetBytes($"diff\n{line}\n")));
        }

        Assert.Empty(Coder(["src/l"], "src/", Encoding.UTF8.GetBytes("new file mode 120000\r\n")));
    }

    [Fact]
    public void Only_added_lines_are_scanned_and_a_plus_plus_plus_line_is_a_header()
    {
        string text = "--- a/f\n+++ b/f\n@@ -1,2 +1,2 @@\n-removed line\n+added line\n context line\n++plus-prefixed\n"
                      + $"+++ {AnthropicKey}\n-{AnthropicKey}";
        Assert.Equal("added line\n+plus-prefixed", PatchText.AddedLines(text));
        Assert.Equal(
            ["the change adds what looks like an Anthropic key or token"],
            Coder(["src/a.cs"], "src", Patch($"+{AnthropicKey}")));
        Assert.Empty(Coder(["src/a.cs"], "src", Patch($"+++ {AnthropicKey}")));
        Assert.Empty(Coder(["src/a.cs"], "src", Patch($"-{AnthropicKey}", $" {AnthropicKey}")));
    }

    [Theory]
    [InlineData("\f")]
    [InlineData("\v")]
    [InlineData("\r")]
    [InlineData("\x1c")]
    [InlineData("\x1d")]
    [InlineData("\x1e")]
    [InlineData("\x85")]
    [InlineData("\u2028")]
    [InlineData("\u2029")]
    public void A_secret_or_invisible_character_after_a_python_line_separator_is_still_found(string separator)
    {
        // ME-60: only "\n" ends a line of the patch, so the text after the separator stays in the added line.
        Assert.Equal(
            ["the change adds what looks like an Anthropic key or token"],
            Coder(["src/a.cs"], "src", Encoding.UTF8.GetBytes($"+x{separator}{AnthropicKey}\n")));
        Assert.Equal(
            ["the change adds invisible or bidirectional control characters"],
            Coder(["src/a.cs"], "src", Encoding.UTF8.GetBytes($"+x{separator}a\u200bb\n")));
        Assert.Equal($"x{separator}y", PatchText.AddedLines($"+x{separator}y\n"));
        Assert.NotEmpty(Coder(["src/a.cs"], "src", Encoding.UTF8.GetBytes($"+x\n+{AnthropicKey}\n")));
    }

    [Fact]
    public void Invisible_characters_in_added_lines_are_refused_but_not_elsewhere()
    {
        string[] hidden = ["\u200B", "\u202E", "\u2066", "\uFEFF", "\U000E0041"];
        foreach (string c in hidden)
        {
            Assert.Equal(
                ["the change adds invisible or bidirectional control characters"],
                Coder(["src/a.cs"], "src", Patch($"+a{c}b")));
            Assert.Empty(Coder(["src/a.cs"], "src", Patch($" a{c}b", $"-a{c}b")));
        }
    }

    [Fact]
    public void Engine_literals_are_found_by_value_and_never_named()
    {
        string[] literals = ["abcd1234efgh"];
        IReadOnlyList<string> found = ChangeValidator.Validate("coder", "7", ["src/a.cs"], "src", Patch("+has abcd1234efgh in it"), literals);
        Assert.Equal(["the change adds what looks like a token the engine holds"], found);
        Assert.DoesNotContain("abcd1234efgh", string.Join(" ", found));
        Assert.Empty(ChangeValidator.Validate("coder", "7", ["src/a.cs"], "src", Patch("+short"), ["short"]));
        Assert.Empty(ChangeValidator.Validate("coder", "7", ["src/a.cs"], "src", Patch("+has abcd1234efgh in it")));
    }

    [Fact]
    public void Reasons_come_in_the_order_of_the_python()
    {
        byte[] patch = Encoding.UTF8.GetBytes($"new file mode 120000\n+a\u200Bb {AnthropicKey}\n");
        Assert.Equal(
            [
                "unsafe path: ../x",
                "outside the paths the approved plan declares: other/a",
                "the change contains a symlink or a submodule",
                "the change adds invisible or bidirectional control characters",
                "the change adds what looks like an Anthropic key or token",
            ],
            Coder(["../x", "other/a"], "src", patch));
    }

    [Fact]
    public void A_secret_is_never_in_a_reason()
    {
        IReadOnlyList<string> reasons = Coder(["src/a.cs"], "src", Patch($"+{AnthropicKey}"));
        Assert.DoesNotContain(AnthropicKey, string.Join(" ", reasons));
    }

    [Fact]
    public void Invalid_utf8_is_decoded_with_replacement_and_still_scanned()
    {
        byte[] patch = [.. Encoding.UTF8.GetBytes("+ÿ"), 0xff, .. Encoding.UTF8.GetBytes($"{AnthropicKey}\n")];
        Assert.Equal(["the change adds what looks like an Anthropic key or token"], Coder(["src/a.cs"], "src", patch));
    }
}
