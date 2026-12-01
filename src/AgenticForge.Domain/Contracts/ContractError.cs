using System.Collections.Generic;
using System.Linq;

namespace AgenticForge.Domain.Contracts;

/// <summary>
/// One reason a payload is not valid. <see cref="Location"/> is a JSON Pointer (RFC 6901) into the payload; it is empty
/// when the whole payload is refused.
/// </summary>
public sealed record ContractError(string Location, string Code, string Message);

