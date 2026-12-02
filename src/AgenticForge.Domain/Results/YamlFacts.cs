using System.Collections.Generic;

namespace AgenticForge.Domain.Results;

/// <summary>
/// The validated values the legacy YAML fence is generated from. A null value is a key the agent did not write. Counts
/// are non-negative integers, already validated against the contract.
/// </summary>
/// <param name="Status">The status of the block.</param>
/// <param name="Type">The kind of request (BA and Planner).</param>
/// <param name="PlanDir">The claimed plan folder (Planner).</param>
/// <param name="TasksApp">The application task count, when the block has a <c>tasks</c> object.</param>
/// <param name="TasksInfra">The infrastructure task count, when the block has one.</param>
/// <param name="Paths">The declared paths; an empty list writes no key.</param>
/// <param name="Build">The build outcome.</param>
/// <param name="Tests">The test outcome.</param>
/// <param name="Verdict">The Reviewer's verdict.</param>
/// <param name="Blocking">The count of blocking findings.</param>
/// <param name="Advisory">The count of advisory findings.</param>
public sealed record YamlFacts(
    string Status,
    string? Type,
    string? PlanDir,
    long? TasksApp,
    long? TasksInfra,
    IReadOnlyList<string> Paths,
    string? Build,
    string? Tests,
    string? Verdict,
    long? Blocking,
    long? Advisory);
