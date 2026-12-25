# Check Git changes against a plan

Run from the repository root or pass it with `--root`. Use `--plan` to select
the JSON plan whose task `writes` define the allowed paths.

```sh
# Inspect staged, unstaged and untracked files, including pre-existing edits.
codex-flow changes --plan .workbench/plan.json

# Compare origin/main with the current commit, ignoring local edits.
codex-flow changes --plan .workbench/plan.json --base origin/main

# Check two specific commits against a single task's scope.
codex-flow changes --plan .workbench/plan.json --base origin/main --head review/topic --task docs --strict
```

With `--base REF`, the check compares the two committed trees directly.
`--head REF` defaults to `HEAD` and requires `--base`. Both commits must be
available locally. Use a branch, remote-tracking ref, tag pointing to a
commit, or commit SHA. Options, ranges and revision expressions such as
`HEAD~1` are rejected. The check resolves each ref to a commit ID before
running Git with external diff programs and text conversion disabled.
It does not switch branches, stage files, commit or clean up changes.

## Read the result

Each entry in `files` has a repository-relative `path`, a `status` and a list
of task IDs in `owners`. A write path matches a literal file or directory
prefix, ignoring case. For example, `src` covers `src/app.py` and excludes
`src2/app.py`. A detected rename produces two `renamed` entries, so moving
a file into scope still exposes an out-of-scope source path.

- `outside` lists paths with no matching task.
- `ambiguous` lists paths matched by multiple tasks.
- `warnings` describes the snapshot. Ownership reflects declared scope and
  does not identify who made an edit.

Repeat `--task ID` to restrict matching to selected tasks. The same paths
are checked, so a path owned only by an excluded task appears in `outside`.
The command exits with **0** after a successful inspection. With `--strict`,
it still prints the result and exits with **1** if either `outside` or
`ambiguous` contains paths. Invalid arguments, unknown refs and other
inspection errors exit with **2**.

## Read-only pull request check

Paste this step into a GitHub Actions `pull_request` job with `contents: read`
permission. Install Codex Flow from a trusted source, supply a reviewed plan
at `.workbench/plan.json` and check out enough history for both commits
(for example, use `fetch-depth: 0`). Explicit event SHAs keep the check
independent of the runner's checked-out merge commit.

```yaml
- name: Check pull request paths
  shell: bash
  env:
    BASE_SHA: ${{ github.event.pull_request.base.sha }}
    HEAD_SHA: ${{ github.event.pull_request.head.sha }}
  run: >-
    codex-flow changes --plan .workbench/plan.json
    --base "$BASE_SHA" --head "$HEAD_SHA" --strict
```

If the branches have diverged, a direct comparison includes changes unique
to the base branch. To check only what the topic branch changed since the
common ancestor, use the same environment variables in a Bash step with
the relevant history available.

```sh
ancestor=$(git merge-base "$BASE_SHA" "$HEAD_SHA") || exit 2
codex-flow changes --plan .workbench/plan.json --base "$ancestor" --head "$HEAD_SHA" --strict
```

## Python API

```python
from workbench.changes import inspect_changes

result = inspect_changes(root, plan, task_ids=None, base="origin/main", head="HEAD")
```

Omit both `base` and `head` for the original worktree snapshot.
`task_ids=None` selects all tasks. An empty list or an unknown task ID
raises `ValueError`. The keyword-only `trust_root=True` option corresponds
to `--trust-root` and applies only to this inspection. Use it only for
a repository you trust.
