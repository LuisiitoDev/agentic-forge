namespace AgenticForge.Infrastructure.AgentResults;

public static class CountReader
{
    public const string CountNotInteger = "count-not-integer";

    public static CountReading Read(string? raw)
    {
        if (string.IsNullOrEmpty(raw))
        {
            return CountReading.Refused(CountNotInteger);
        }

        foreach (char character in raw)
        {
            if (character < '0' || character > '9')
            {
                return CountReading.Refused(CountNotInteger);
            }
        }

        return CountReading.Accepted(raw);
    }
}
