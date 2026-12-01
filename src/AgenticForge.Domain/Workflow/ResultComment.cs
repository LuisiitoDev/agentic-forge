using System;
using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Workflow;

/// <summary>A result comment as the Application read it from GitHub. <paramref name="Status"/> is the YAML `status` text.</summary>
public sealed record ResultComment(string? Author, string CreatedAt, string Body, string Status);

