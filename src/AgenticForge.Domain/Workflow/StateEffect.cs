namespace AgenticForge.Domain.Workflow;

/// <summary>What a decision does to the state labels.</summary>
public readonly record struct StateEffect(StateEffectKind Kind, StateLabel? Label = null)
{
    public static StateEffect Keep => new(StateEffectKind.Keep);

    public static StateEffect Clear => new(StateEffectKind.Clear);

    public static StateEffect Set(StateLabel label) => new(StateEffectKind.Set, label);

    public static StateEffect Remove(StateLabel label) => new(StateEffectKind.Remove, label);
}

