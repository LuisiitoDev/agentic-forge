namespace AgenticForge.Infrastructure.AgentResults;

internal sealed record JsonFenceExtraction
{
    private JsonFenceExtraction(string? text, int closingLine, string? code, string? message)
    {
        Text = text;
        ClosingLine = closingLine;
        Code = code;
        Message = message;
    }

    internal string? Text { get; }

    /// <summary>Index of the line that closes the fence; the body starts on the next line.</summary>
    internal int ClosingLine { get; }

    internal string? Code { get; }

    internal string? Message { get; }

    internal bool IsFound => Text is not null;

    internal static JsonFenceExtraction Found(string text, int closingLine) => new(text, closingLine, null, null);

    internal static JsonFenceExtraction Failed(string code, string message) => new(null, -1, code, message);
}
