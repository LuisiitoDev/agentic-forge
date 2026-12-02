using System.Collections.Generic;

namespace AgenticForge.Domain.Results;

/// <summary>One closed code fence of a result: its lower-cased label, its lines, and the index of the line after it.</summary>
/// <param name="Info">The text after the opening backticks, trimmed and lower-cased.</param>
/// <param name="Content">The lines between the opening and the closing line.</param>
/// <param name="After">The index of the first line after the closing line.</param>
public sealed record ResultFence(string Info, IReadOnlyList<string> Content, int After);
