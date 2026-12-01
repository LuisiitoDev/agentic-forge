using System;
using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Workflow;

/// <summary>A result that passed the trust rule. The status is already parsed.</summary>
public sealed record TrustedResult(Stage Stage, string CreatedAt, AgentStatus Status);

