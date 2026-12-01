# Quickstart: validate the baseline

```bash
git rev-parse HEAD                                  # equals the commit in baseline/00-index.md
git show HEAD:.github/forge/orchestrate.py | sed -n '<start>,<end>p'   # any citation resolves
git worktree add "$SCRATCH/head-tests" HEAD && (cd "$SCRATCH/head-tests" && python3 .github/forge/tests/run.py)
# every register row has a test or GAP:
grep -c '^| B-' baseline/40-register.md; grep -c 'GAP' baseline/40-register.md
# no repository file outside the spec folder changed:
git status --short | grep -v '^?? specs/\|^?? .specify\|^ M\|^D \|^??'   # nothing new from this feature
```

Spot check (SC-002): pick 20 register rows at random; each citation shows the cited behaviour.
Divergence check (SC-004): rerun the probe in `50-path-divergences.md` with `python3 -I`; results match the table.
