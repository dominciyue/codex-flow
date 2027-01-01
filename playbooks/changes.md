# Review Git changes

## Review local changes

From a trusted Git repository root, run `codex-flow brief --changed`. Add
`--root <folder>` to target a different repository. You get one Markdown
brief per independent review, separated by `---`. The command leaves the
board alone, even when a plan already exists. Review the filenames before
sharing them. No excerpts or diffs are included.

Git status supplies staged, unstaged and untracked names. Reviewers see
the current working files, which can differ from the index. A renamed
file can be reviewed at its new path. Changed-file reviews also pick up
HTML and HTM pages, CSS, Sass, SCSS, Less and JSON files such as translation
catalogs. Common HTML report and handoff names are excluded. A custom export
name can still look like a source page.
Deleted files, hidden paths, links, common generated files, lockfiles,
likely secrets and unsupported file types are skipped. These filters use
names only. Inspect the selected paths before handing them to a reviewer.

The bounded scan
selects up to 24 files per task and four source areas, plus tests and
docs/configuration. A partial result shows the number of paths covered.
Both sides of renames count, and the top-level `.workbench/` is excluded.
Check `git status` for omissions. With no eligible changes the CLI exits
with code 2 and leaves the project alone.

To track reviews on a new board, inspect the proposed tasks first.

```sh
codex-flow init --changed --preview
codex-flow init --changed
codex-flow next
```

The saved plan captures paths at creation time. It never overwrites a plan
or prior progress. If either already exists, follow the printed commands
to [find a saved plan](../docs/plans.md) or start a separate review.
With multiple review tasks, the final summary waits
for all of them. The default limit is three parallel tasks. Set
`--max-parallel 6` on both `init` commands to schedule every independent
brief in the first wave.

## 中文速览

在可信的 Git 仓库根目录运行 `codex-flow brief --changed --lang zh`，即可按改动生成只读简报。它不读取旧计划、不写入进度，也不调用模型。分享前请检查路径。简报不含源码和差异片段。

范围包括已暂存、未暂存和未跟踪的文件，也涵盖 HTML、HTM、CSS、Sass、SCSS、Less 以及翻译文案等 JSON 改动。审查者看到的是工作区当前版本，可能与暂存区不同。已删除的文件、隐藏项、链接、常见生成文件和锁文件、疑似敏感或不支持的文件会跳过。常见的交接页和测试报告按路径名排除，自定义文件名的导出页仍有可能入选，请在分发前核对。

每项最多选 24 个文件，最多分为 4 个源码区域，另有测试、文档与配置。改名前后的路径分别计数，根目录的 `.workbench/` 不计入。若提示只覆盖部分路径，请对照 `git status` 核查。没有可审查的改动时退出码为 2。

需要持续跟进时，先用 `codex-flow init --changed --preview --lang zh` 确认范围，去掉 `--preview` 创建新计划，再运行 `codex-flow`。计划保留创建时选中的路径，不会自动跟随之后的改动。如果已有计划或进度，按提示查找旧计划或另开一次审查。

## Check Git changes against a plan

The separate `changes` command compares paths with declared write scopes.
The read-only tasks above intentionally have no write permissions.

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
