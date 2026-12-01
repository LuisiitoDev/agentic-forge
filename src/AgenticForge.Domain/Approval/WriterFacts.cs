using System;

namespace AgenticForge.Domain.Approval;

/// <summary>
/// Facts about the sender, gathered by the Application. A null account type or permission means the lookup failed.
/// Values are trimmed, as the Python strips the jq output (orchestrate.py:378, 386).
/// </summary>
public sealed record WriterFacts(string Login, string? AccountType, string? Permission);

