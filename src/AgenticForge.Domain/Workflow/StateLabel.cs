using System;
using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Workflow;

/// <summary>The request's state labels (orchestrate.py:53). At most one is on an issue after any transition (DR-011).</summary>
public enum StateLabel
{
    NeedsClarification,
    Planning,
    SpecReview,
    NeedsReview,
    Blocked,
}

