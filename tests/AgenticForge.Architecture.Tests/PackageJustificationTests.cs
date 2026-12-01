using System.IO;
using System.Linq;
using System.Xml.Linq;
using Xunit;

namespace AgenticForge.Architecture.Tests;

/// <summary>AR-08: every package in Directory.Packages.props has a written justification in docs/architecture/layering.md.</summary>
public class PackageJustificationTests
{
    [Fact]
    public void AR08EveryPackageIsJustified()
    {
        var props = XDocument.Load(Path.Combine(Solution.Root, "Directory.Packages.props"));
        var packages = props.Descendants("PackageVersion").Select(e => (string?)e.Attribute("Include") ?? string.Empty).ToList();
        var docPath = Path.Combine(Solution.Root, "docs", "architecture", "layering.md");
        Assert.True(File.Exists(docPath), "AR-08: docs/architecture/layering.md is missing");
        var doc = File.ReadAllText(docPath);
        var missing = packages.Where(p => !doc.Contains(p, System.StringComparison.Ordinal)).ToList();
        Assert.True(missing.Count == 0, "AR-08 packages without a justification: " + string.Join(", ", missing));
    }
}
