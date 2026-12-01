namespace AgenticForge.Domain.Workflow;

public enum StateEffectKind
{
    /// <summary>Leave the state labels as they are.</summary>
    Keep,

    /// <summary>Remove every state label (clear_state).</summary>
    Clear,

    /// <summary>Remove every other state label and add this one (set_state).</summary>
    Set,

    /// <summary>Remove this one state label only.</summary>
    Remove,
}

/// <summary>What a decision does to the state labels.</summary>
public readonly record struct StateEffect(StateEffectKind Kind, StateLabel? Label = null)
{
    public static StateEffect Keep => new(StateEffectKind.Keep);

    public static StateEffect Clear => new(StateEffectKind.Clear);

    public static StateEffect Set(StateLabel label) => new(StateEffectKind.Set, label);

    public static StateEffect Remove(StateLabel label) => new(StateEffectKind.Remove, label);
}
