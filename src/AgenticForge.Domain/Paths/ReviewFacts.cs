using System.Collections.Generic;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Domain.Paths;

/// <summary>
/// Facts for the review gate, gathered by the Application. <paramref name="ChangedFiles"/> and
/// <paramref name="ApprovedPaths"/> are null when they cannot be read.
/// </summary>
public sealed record ReviewFacts(IReadOnlyList<string>? ChangedFiles, IReadOnlyList<string>? ApprovedPaths, string Issue, SensitivePaths Sensitive);

