# Check a plan on GitHub

The [composite action](../action.yml) uses the runner's Python 3.11+ and Bash. It installs no packages and never starts Codex. The checked-out repository needs a plan in version control. Use a path such as `plans/review.json`, keeping private state and receipts out of Git.

## Validate the plan

Save this workflow in your repository, replacing the plan path as needed.

```yaml
name: Check plan
on: [pull_request]
permissions:
  contents: read

jobs:
  plan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          persist-credentials: false
      - uses: actions/setup-python@v7
        with:
          python-version: "3.13"
      - uses: dominciyue/codex-flow@v1.13.0
        id: flow
        with:
          plan: plans/review.json
```

A valid plan passes even if two independent tasks have overlapping file scopes. The scheduler separates conflicting tasks. The action reports counts in the job summary and exposes numeric outputs named `tasks`, `waves`, `conflicts`, `outside` and `ambiguous`. Without a comparison, the last two are zero.

## Check committed paths

Set `fetch-depth: 0` on the checkout step, then replace the final step with the following block.

```yaml
      - uses: dominciyue/codex-flow@v1.13.0
        id: flow
        with:
          plan: plans/review.json
          base: ${{ github.event.pull_request.base.sha }}
          head: ${{ github.event.pull_request.head.sha }}
          strict: "true"
```

This compares two committed trees. If the base branch advanced independently, use the [merge-base example](../playbooks/changes.md) to isolate the topic branch. The default head is `HEAD`. A strict comparison fails when a changed path falls outside every declared write scope or matches more than one task. A read-only plan has no write scopes, so any change will fail strict mode.

## Bounds and trust

The action accepts a workspace-relative plan file up to 1,000,000 bytes with at most 200 tasks. Linked paths are rejected. Only counts and fixed messages go into the job summary. Use `codex-flow check --plan plans/review.json` and `codex-flow changes --plan plans/review.json --base REF` locally for details.

A contributor can change a plan checked out from their branch. For enforcement, supply a reviewed plan from a trusted revision and pin the action to a reviewed commit. Use a read-only pull request workflow without secrets. This check describes path ownership and cannot establish the safety of a change.
