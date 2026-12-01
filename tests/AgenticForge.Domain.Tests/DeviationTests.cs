using AgenticForge.Domain.Paths;
using Xunit;

namespace AgenticForge.Domain.Tests;

/// <summary>
/// D-001 (spec.md, ADR-0036): the Domain refuses `..` anywhere in a path. The Python refuses only a `..` segment
/// (orchestrate.py:185, 202-203). Each test names the Python outcome it differs from. The rows that must not change are
/// marked as parity.
/// </summary>
public class DeviationTests
{
    /// <summary>
    /// Python: orchestrate.py:202-208 accepts `file..txt` when it is approved (no `/../` segment, equal to an approved
    /// path). The Domain refuses it.
    /// </summary>
    [Fact]
    public void D001FileDotDotTxtIsRefusedByScopeEvenWhenItIsApproved() =>
        Assert.Equal(["file..txt"], PathScope.Of(["file..txt"], "12").Violations(["file..txt"]));

    /// <summary>
    /// Python: orchestrate.py:185-190 is not a hit for `file..txt` (no `/../` segment, not under an `infra` prefix).
    /// The Domain counts it as a sensitive hit, the strict side (spec Q-7).
    /// </summary>
    [Fact]
    public void D001FileDotDotTxtIsASensitiveHit() =>
        Assert.Equal(["file..txt"], new SensitivePaths("infra/").Hits(["file..txt"]));

    /// <summary>
    /// Python: orchestrate.py:202-203 refuses a `..` segment. The Domain refuses it too (parity, not a deviation).
    /// </summary>
    [Fact]
    public void D001SegmentDotDotIsRefusedAsInThePython() =>
        Assert.Equal(["a/../b"], PathScope.Of(["a"], "12").Violations(["a/../b"]));

    /// <summary>
    /// Python: orchestrate.py:202-208 accepts `a..b/x` under an approved `a..b`. The Domain refuses it.
    /// </summary>
    [Fact]
    public void D001DirectoryDotDotIsRefusedUnderAnApprovedPath() =>
        Assert.Equal(["a..b/x"], PathScope.Of(["a..b"], "12").Violations(["a..b/x"]));

    /// <summary>
    /// Parity: names without `..` are unchanged. `file.txt`, `.hidden` and `a.b/c` are accepted under their approved paths,
    /// as in the Python (orchestrate.py:207; validate_changes.py:44 only refuses `..`).
    /// </summary>
    [Theory]
    [InlineData("file.txt", "file.txt")]
    [InlineData(".hidden", ".hidden")]
    [InlineData("a.b/c", "a.b")]
    public void D001ParityRowsNamesWithoutDotDotAreAccepted(string changed, string approved) =>
        Assert.Empty(PathScope.Of([approved], "12").Violations([changed]));
}
