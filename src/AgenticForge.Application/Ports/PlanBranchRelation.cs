namespace AgenticForge.Application.Ports;

/// <summary>
/// How a plan pull request head relates to the approved plan commit (ADR-0047 decision 7). Two facts are enough for the
/// review binding: whether the plan commit is an ancestor of the head, and whether every commit after it was made only by
/// the engine identity (author and committer). <see cref="OnlyEngineCommitsSince"/> means nothing when
/// <see cref="PlanCommitIsAncestor"/> is false.
/// </summary>
/// <param name="PlanCommitIsAncestor">True when the plan commit is an ancestor of the head.</param>
/// <param name="OnlyEngineCommitsSince">True when every commit in plan commit..head has the engine identity as author and committer.</param>
public sealed record PlanBranchRelation(bool PlanCommitIsAncestor, bool OnlyEngineCommitsSince);
