namespace AgenticForge.Infrastructure.AgentResults;

public sealed record CountReading
{
    private CountReading(bool isRefused, string? digits, string? refusalCode)
    {
        IsRefused = isRefused;
        Digits = digits;
        RefusalCode = refusalCode;
    }

    public bool IsRefused { get; }

    public string? Digits { get; }

    public string? RefusalCode { get; }

    public static CountReading Accepted(string digits) => new(false, digits, null);

    public static CountReading Refused(string code) => new(true, null, code);
}
