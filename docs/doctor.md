# Check your setup offline

Run this from your project directory, even before creating a plan.

```sh
codex-flow doctor
```

A new directory can pass with warnings. You can still explore the bundled
demo with `codex-flow serve --port 0 --open`. To create your own plan, run
`codex-flow init --preview`, inspect the proposed tasks, then run
`codex-flow init`. Run the doctor again to check the result.

## Command and results

```text
codex-flow doctor [--root PATH] [--json] [--require-dispatch]
```

`--root` selects a project directory. It defaults to the current directory.
The doctor looks for the default project files there only. It never uses the
demo as a substitute for a missing project plan.

| Check | What to do if it fails |
| --- | --- |
| `assets` | Restore the complete source checkout or reinstall the wheel. The doctor checks bundled plans, templates, guides, dashboard files, schema and examples. |
| `root` | Choose an existing, readable directory. |
| `plan` | Check [the plan format](plan-format.md) and the permissions on `.workbench/plan.json`. If saved state exists without a plan, back it up and restore its matching plan first. |
| `state` | Back up `.workbench/plan.state.json` and recover a matching plan and state pair. A missing state file is normal before the first progress update. |
| `batch` | Run `codex-flow next` to check progress. If only write tasks are ready, use `codex-flow brief --batch` to review them for manual assignment. |
| `git` | Select the root of a trusted Git working tree. |
| `codex` | Add the trusted executable directory to `PATH` as an absolute path. POSIX requires executable `codex`. Windows requires native `codex.exe`. The runner skips the project root and current directory. |

By default, a missing plan, Git root marker or Codex executable produces a
warning. Damaged resources, an invalid directory, or a broken plan or state
produce errors. The doctor skips dependent checks if their inputs are missing.
Use regular, unlinked project files inside a real `.workbench` directory.

For a machine-readable check before [dispatch](../playbooks/dispatch.md), run

```sh
codex-flow doctor --root . --require-dispatch --json
```

`--require-dispatch` makes those warnings errors and adds the batch check.
The JSON object has an `ok` boolean and a `checks` array. Each check has an
`id`, a `status` of `ok`, `warn` or `error`, an English `message` and a `hint`
string. The hint may be empty. Any error makes `ok` false.

## What stays offline

The doctor writes no project files, launches no processes and makes no network
requests. It does not read account credentials, session logs or files named
in tasks. Reports omit private paths, task text, evidence and raw exceptions.

Both `doctor` and `dispatch --execute` check for a local `.git/HEAD` or the
header of a worktree `.git` file. These checks do not follow the worktree
pointer, verify repository integrity or establish trust. Codex discovery uses the dispatch runner's
lookup rules. Sign-in, version compatibility and account access remain
unchecked. Review the project and preview the prompts with
`codex-flow dispatch` before considering execution.
