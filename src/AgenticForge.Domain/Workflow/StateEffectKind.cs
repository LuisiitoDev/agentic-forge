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

