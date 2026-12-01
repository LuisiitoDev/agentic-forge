using System.Collections.Generic;
using System.Linq;
using Xunit;

namespace AgenticForge.Architecture.Tests;

/// <summary>AR-05: the declared project graph has no cycle, direct or transitive.</summary>
public class CycleTests
{
    /// <summary>Returns the first cycle found as a path, or an empty list.</summary>
    internal static IReadOnlyList<string> FindCycle(IReadOnlyDictionary<string, IReadOnlySet<string>> graph)
    {
        var state = new Dictionary<string, int>();
        var stack = new List<string>();

        IReadOnlyList<string> Visit(string node)
        {
            state[node] = 1;
            stack.Add(node);
            foreach (var next in graph.GetValueOrDefault(node) ?? new HashSet<string>())
            {
                var s = state.GetValueOrDefault(next);
                if (s == 1)
                {
                    return stack.Skip(stack.IndexOf(next)).Append(next).ToList();
                }

                if (s == 0)
                {
                    var found = Visit(next);
                    if (found.Count > 0)
                    {
                        return found;
                    }
                }
            }

            stack.RemoveAt(stack.Count - 1);
            state[node] = 2;
            return [];
        }

        foreach (var node in graph.Keys)
        {
            if (state.GetValueOrDefault(node) == 0)
            {
                var found = Visit(node);
                if (found.Count > 0)
                {
                    return found;
                }
            }
        }

        return [];
    }

    [Fact]
    public void AR05NoProjectCycle()
    {
        var cycle = FindCycle(Solution.DeclaredReferences());
        Assert.True(cycle.Count == 0, "AR-05 cycle: " + string.Join(" -> ", cycle));
    }

    [Fact]
    public void AR05DetectorFindsATransitiveCycle()
    {
        var graph = new Dictionary<string, IReadOnlySet<string>>
        {
            ["a"] = new HashSet<string> { "b" },
            ["b"] = new HashSet<string> { "c" },
            ["c"] = new HashSet<string> { "a" },
        };
        Assert.Equal(["a", "b", "c", "a"], FindCycle(graph));
    }
}
