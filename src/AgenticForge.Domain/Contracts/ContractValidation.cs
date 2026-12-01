using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Contracts;

/// <summary>The outcome of validating one payload. Valid only when there are no errors.</summary>
public sealed class ContractValidation
{
    internal ContractValidation(IEnumerable<ContractError> errors)
    {
        // The same constraint can be reached through allOf and if/then; each distinct reason is reported once.
        Errors = errors.Distinct().ToArray();
    }

    public bool IsValid => Errors.Count == 0;

    public IReadOnlyList<ContractError> Errors { get; }
}

