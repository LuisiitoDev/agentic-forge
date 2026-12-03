using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using AgenticForge.Application.Ports;
using AgenticForge.Domain.Changes;
using AgenticForge.Domain.Guard;
using AgenticForge.Domain.Results;
using AgenticForge.Domain.Workflow;

namespace AgenticForge.Application.Requests;

/// <summary>
/// The delivery decision of an agent job (<c>deliver()</c> and <c>publish()</c> of <c>deliver.py</c>): validate the agent's
/// result and changes, push them through <see cref="IChangePublisher"/> when they pass, and decide the comment to post. It
/// posts nothing and runs no git; the caller posts <see cref="PublishChangesOutcome.Comment"/>.
/// </summary>
/// <remarks>
/// Order, as in the Python: the job fails (nothing posted) for an unknown agent, bad inputs, a heading that is not
/// `## {Role} result: {status}` or a result over 60,000 bytes; HTML comments are removed; a secret in the result replaces it
/// with a blocked one and blocks everything; a `Plan commit:` line written by any agent is refused; a result in the JSON
/// protocol is rebuilt by <see cref="IResultCommentBuilder"/> (refused: a blocked result), any other is the legacy YAML
/// result, neutralized. Only a Planner or a Coder with a patch whose status is not `blocked` and whose result was not
/// refused goes on: the changes are validated (<see cref="ChangeValidator"/>, the Coder's scope is the paths of the approved
/// plan, ADR-0030), the Coder's patch is bound to the approved plan commit (ADR-0047 decision 7), then
/// <see cref="IChangePublisher"/> pushes. A Planner's comment gets `Plan commit: &lt;head&gt;` directly under the heading, and
/// the risky files are appended for review.
/// <para>
/// Trust is by author: the approved plan is the newest comment by the bot login that starts with the Planner heading, on the
/// issue or the plan pull request, as <see cref="DecideReviewStart"/> reads it. Any other comment is never read. A plan the
/// reader refuses gives no paths, so the Coder may change nothing (invariant 6).
/// </para>
/// </remarks>
public sealed class PublishChanges
{
    private const int MaxResultBytes = 60000;

    private static readonly Regex HtmlComment = new(
        "<!--.*?-->", RegexOptions.CultureInvariant | RegexOptions.Singleline, TimeSpan.FromSeconds(1));

    private static readonly Regex RepositoryName = new(
        "^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$", RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1));

    private readonly IGitHubReader _github;
    private readonly IAgentResultReader _results;
    private readonly IPlanBranchHistory _history;
    private readonly IResultCommentBuilder _comments;
    private readonly IChangePublisher _publisher;
    private readonly string _botLogin;

    /// <summary>
    /// Creates the use case. <paramref name="botLogin"/> is the exact login of the engine's bot, whose Planner result is the
    /// approved plan; empty means no result is trusted, so the Coder may change nothing.
    /// </summary>
    public PublishChanges(
        IGitHubReader github,
        IAgentResultReader results,
        IPlanBranchHistory history,
        IResultCommentBuilder comments,
        IChangePublisher publisher,
        string botLogin)
    {
        _github = github ?? throw new ArgumentNullException(nameof(github));
        _results = results ?? throw new ArgumentNullException(nameof(results));
        _history = history ?? throw new ArgumentNullException(nameof(history));
        _comments = comments ?? throw new ArgumentNullException(nameof(comments));
        _publisher = publisher ?? throw new ArgumentNullException(nameof(publisher));
        _botLogin = botLogin ?? throw new ArgumentNullException(nameof(botLogin));
    }

    /// <summary>Validates, publishes when allowed, and decides the comment to post.</summary>
    public async Task<PublishChangesOutcome> ExecuteAsync(PublishChangesRequest request, CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(request);

        var title = TitleOf(request.Agent);
        if (title is null)
        {
            return PublishChangesOutcome.Fail("unknown agent");
        }

        if (!RepositoryName.IsMatch(request.Request.Repository) || request.Request.Issue < 0 || request.PullRequest < 0)
        {
            return PublishChangesOutcome.Fail("bad inputs");
        }

        if (!HasHeading(request.Result, title))
        {
            return PublishChangesOutcome.Fail($"The result does not start with '## {title} result: <status>'");
        }

        if (Encoding.UTF8.GetByteCount(request.Result) > MaxResultBytes)
        {
            return PublishChangesOutcome.Fail("The result is too long");
        }

        var (comment, reasons) = Prepare(request, title);
        var status = ResultStatus.OfYaml(comment);
        var writes = request.Agent is "planner" or "coder";
        if (!writes || request.Patch.Length == 0 || status == "blocked" || reasons.Count > 0)
        {
            return PublishChangesOutcome.Posted(comment, reasons);
        }

        return await DeliverChangesAsync(request, title, comment, cancellationToken).ConfigureAwait(false);
    }

    private static string? TitleOf(string agent) => agent switch
    {
        "ba" => "BA",
        "planner" => "Planner",
        "coder" => "Coder",
        "reviewer" => "Reviewer",
        _ => null,
    };

    /// <summary>`## {Title} result: [a-z-]+` is the whole first line.</summary>
    private static bool HasHeading(string result, string title)
    {
        var prefix = $"## {title} result: ";
        var end = result.IndexOf('\n', StringComparison.Ordinal);
        var first = end < 0 ? result : result[..end];
        var status = first.Length > prefix.Length ? first[prefix.Length..] : string.Empty;
        return first.StartsWith(prefix, StringComparison.Ordinal)
            && status.Length > 0
            && status.All(c => c is >= 'a' and <= 'z' or '-');
    }

    /// <summary>
    /// The comment the agent's result becomes and, when the engine refused the result, the reasons. Any reason means nothing
    /// the agent produced may be published.
    /// </summary>
    private (string Comment, IReadOnlyList<string> Reasons) Prepare(PublishChangesRequest request, string title)
    {
        var result = HtmlComment.Replace(request.Result, string.Empty);
        var leaked = SecretScanner.Find(result, request.SecretLiterals);
        if (leaked.Count > 0)
        {
            // Nothing the agent produced is posted, not even its text: the result itself carries the credential.
            IReadOnlyList<string> found = leaked.Select(kind => $"the result contained what looks like {kind}").ToList();
            return (DeliveryTexts.Rejected(title, request.Agent, found), found);
        }

        if (PlanCommitLine.IsPresentIn(result))
        {
            // Only the engine writes this line, under the heading, after its own push (ADR-0047 decision 7).
            IReadOnlyList<string> forged = ["the result contains a 'Plan commit:' line, which only the engine writes"];
            return (ResultNeutralizer.Neutralize(DeliveryTexts.Rejected(title, request.Agent, forged)), forged);
        }

        if (!ResultProtocol.UsesJsonBlock(result))
        {
            return (ResultNeutralizer.Neutralize(result), []);
        }

        var built = _comments.Build(result, request.Agent);
        return built.IsAccepted
            ? (built.Comment!, [])
            : (ResultNeutralizer.Neutralize(DeliveryTexts.Rejected(title, request.Agent, built.Reasons)), built.Reasons);
    }

    private async Task<PublishChangesOutcome> DeliverChangesAsync(
        PublishChangesRequest request, string title, string comment, CancellationToken cancellationToken)
    {
        var coder = request.Agent == "coder";
        var plan = coder ? await LatestPlanAsync(request, cancellationToken).ConfigureAwait(false) : null;
        var allowed = plan is null ? string.Empty : string.Join("\n", ApprovedPathsOf(plan) ?? []);

        var reasons = ChangeValidator.Validate(
            request.Agent,
            request.Request.Issue.ToString(CultureInfo.InvariantCulture),
            request.ChangedNames,
            allowed,
            request.Patch,
            request.SecretLiterals);
        if (reasons.Count == 0 && coder)
        {
            reasons = await PlanBindingReasonsAsync(request, plan, cancellationToken).ConfigureAwait(false);
        }

        if (reasons.Count > 0)
        {
            return PublishChangesOutcome.Posted(DeliveryTexts.Rejected(title, request.Agent, reasons), reasons);
        }

        if (request.PullRequest is null && coder)
        {
            return PublishChangesOutcome.Fail($"A pull request is required to publish {request.Agent} changes");
        }

        var published = await _publisher
            .PublishAsync(new ChangePublication(request.Agent, request.Request, request.PullRequest, request.Branch, request.Patch), cancellationToken)
            .ConfigureAwait(false);
        if (!published.IsPublished)
        {
            return PublishChangesOutcome.Fail(published.Refusal ?? "The changes were not published");
        }

        var head = published.HeadSha!;
        var withLine = request.Agent == "planner" ? DeliveryTexts.WithPlanCommit(comment, head) : comment;
        return PublishChangesOutcome.Pushed(DeliveryTexts.WithRiskyFiles(withLine, RiskyFiles.Select(request.ChangedNames)), head);
    }

    /// <summary>The newest trusted Planner comment of the issue and the plan pull request, or null (deliver.py <c>latest_plan</c>).</summary>
    private async Task<IssueComment?> LatestPlanAsync(PublishChangesRequest request, CancellationToken cancellationToken)
    {
        if (_botLogin.Length == 0)
        {
            return null;
        }

        var comments = new List<IssueComment>(
            await _github.GetCommentsAsync(request.Request.Repository, request.Request.Issue, cancellationToken).ConfigureAwait(false));
        if (request.PullRequest is { } number)
        {
            comments.AddRange(await _github.GetCommentsAsync(request.Request.Repository, number, cancellationToken).ConfigureAwait(false));
        }

        // A stable sort, so of two results with the same time the later one read wins, as Python's sort does.
        return comments
            .Where(c => string.Equals(c.Author, _botLogin, StringComparison.Ordinal) && ResultTrust.StageOf(c.Body) == Stage.Planner)
            .OrderBy(c => c.CreatedAt, StringComparer.Ordinal)
            .LastOrDefault();
    }

    /// <summary>The approved plan's paths, or null when the result is not accepted, names another agent, or its list cannot be read.</summary>
    private IReadOnlyList<string>? ApprovedPathsOf(IssueComment planner)
    {
        var reading = _results.Read(planner.Body);
        var agrees = reading.IsValid && string.Equals(reading.Agent, nameof(Stage.Planner), StringComparison.OrdinalIgnoreCase);
        return agrees ? reading.Plan?.Paths : null;
    }

    /// <summary>
    /// ADR-0047 decision 7 (deliver.py <c>plan_binding_reasons</c>): the plan branch head must be the plan commit the approved
    /// plan names, or descend from it through commits the engine made. A plan without the line is read as before.
    /// </summary>
    private async Task<IReadOnlyList<string>> PlanBindingReasonsAsync(
        PublishChangesRequest request, IssueComment? plan, CancellationToken cancellationToken)
    {
        if (plan is null || request.Branch.Length == 0)
        {
            return [];
        }

        var claim = PlanCommitClaim.Read(plan.Body);
        if (!claim.IsPresent)
        {
            return [];
        }

        if (claim.IsMalformed)
        {
            return ["the approved plan names a plan commit that is not a 40 hex commit"];
        }

        var head = await _github.FindOpenPlanPullRequestAsync(request.Request, cancellationToken).ConfigureAwait(false);
        if (head is null || head.Number != request.PullRequest)
        {
            return ["the head of the plan branch could not be read"];
        }

        if (claim.Matches(head.HeadSha))
        {
            return [];
        }

        var short12 = claim.Sha![..12];
        var relation = await _history.GetRelationAsync(request.Request.Repository, claim.Sha!, head.HeadSha, cancellationToken).ConfigureAwait(false);
        if (relation is null)
        {
            return ["the history of the plan branch could not be read"];
        }

        if (!relation.PlanCommitIsAncestor)
        {
            return [$"the plan branch no longer contains the approved plan commit {short12}"];
        }

        return relation.OnlyEngineCommitsSince
            ? []
            : [$"the plan branch has commits after the approved plan commit {short12} that the engine did not make"];
    }
}
