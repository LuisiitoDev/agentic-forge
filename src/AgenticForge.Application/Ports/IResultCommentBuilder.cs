namespace AgenticForge.Application.Ports;

/// <summary>
/// Validates an agent's raw result written in the JSON protocol and rebuilds it as the engine's own comment (ADR-0047). The
/// Markdown body comes back neutralized (no fetching HTML, no mentions). Never throws on bad input: it refuses.
/// </summary>
public interface IResultCommentBuilder
{
    /// <summary>
    /// The canonical comment of <paramref name="result"/>, or the reasons it is refused. <paramref name="agent"/> is the
    /// dispatched role in lower case; the heading must name it.
    /// </summary>
    BuiltResultComment Build(string result, string agent);
}
