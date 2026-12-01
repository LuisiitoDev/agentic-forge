using System.IO;

namespace AgenticForge.IntegrationTest;

/// <summary>A writer whose WriteLine always fails, to test the Cli's unexpected-exception path in process.</summary>
internal sealed class ThrowingWriter : StringWriter
{
    public override void WriteLine(string? value) => throw new IOException("simulated failure");
}
