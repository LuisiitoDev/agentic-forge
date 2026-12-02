using System;
using AgenticForge.Domain.Intake;

namespace AgenticForge.Application.Intake;

/// <summary>
/// Use case: decide what to do with one issue event of a target (docs/intake-spec.md, ADR-0015). It is the `Decide` of
/// intake.cs. The rules are <see cref="IntakeRules"/>; this class maps in and out of them. Pure, never throws for any
/// event, and sends nothing.
/// </summary>
public static class DecideIntake
{
    /// <summary>Decides the event.</summary>
    public static IntakeAnswer Execute(IntakeEvent intakeEvent)
    {
        ArgumentNullException.ThrowIfNull(intakeEvent);
        var decision = IntakeRules.Decide(new IntakeInput(
            intakeEvent.EventName,
            intakeEvent.Action,
            intakeEvent.Repo,
            intakeEvent.Sender,
            intakeEvent.SenderType,
            intakeEvent.Issue,
            intakeEvent.IsPullRequest,
            intakeEvent.Label,
            intakeEvent.IssueLabels,
            intakeEvent.BotLogin,
            intakeEvent.Delivery));

        if (decision.Outcome == IntakeOutcome.Dispatch && decision.Payload is { } p)
        {
            return IntakeAnswer.ToDispatch(new IntakeDispatch(p.Event, p.Action, p.Target, p.Issue, p.Sender, p.Delivery, p.Label));
        }

        return IntakeAnswer.ToIgnore(IntakeIgnoreReasons.Text(decision.Reason));
    }
}
