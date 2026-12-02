using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Infrastructure.GitHub;

namespace AgenticForge.IntegrationTest;

/// <summary>A <see cref="IGhRunner"/> that records each call and answers with a canned result chosen by the path argument.</summary>
internal sealed class FakeGhRunner : IGhRunner
{
    private readonly Func<IReadOnlyList<string>, GhResult> answer;

    public FakeGhRunner(Func<IReadOnlyList<string>, GhResult> answer)
    {
        this.answer = answer;
    }

    public List<IReadOnlyList<string>> Calls { get; } = [];

    public static FakeGhRunner Returning(string stdout) => new(_ => new GhResult(0, stdout, string.Empty));

    public static FakeGhRunner Failing(string stderr = "boom", string stdout = "") => new(_ => new GhResult(1, stdout, stderr));

    public Task<GhResult> RunAsync(IReadOnlyList<string> arguments, CancellationToken cancellationToken)
    {
        Calls.Add(arguments);
        return Task.FromResult(answer(arguments));
    }
}
