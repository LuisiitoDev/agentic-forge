using System.Linq;

namespace AgenticForge.Infrastructure.AgentResults;

public static class CountReader
{
    public const string CountNotInteger = "count-not-integer";

    public static CountReading Read(string? raw)
    {
        if (string.IsNullOrEmpty(raw) || raw.Any(c => c < '0' || c > '9'))
        {
            return CountReading.Refused(CountNotInteger);
        }

        return CountReading.Accepted(raw);
    }
}
