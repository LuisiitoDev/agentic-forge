using System;
using AgenticForge.Domain.Approval;

namespace AgenticForge.Domain.Workflow;

public enum HumanRoute
{
    Ignored,
    StartRequest,
    Approve,
    Resume,
    Retry,
}

