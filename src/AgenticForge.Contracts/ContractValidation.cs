using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Contracts;

/// <summary>
/// One reason a payload is not valid. <see cref="Location"/> is a JSON Pointer (RFC 6901) into the payload; it is empty
/// when the whole payload is refused.
/// </summary>
public sealed record ContractError(string Location, string Code, string Message);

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
