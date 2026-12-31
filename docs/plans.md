# Find a local plan

Run `codex-flow plans` in your project to see which plans have work in
progress. Each summary includes a command you can copy to inspect the
[next batch](next.md).

```text
codex-flow plans [--root DIR] [--lang en|zh] [--json]
```

For example, a project with a main plan and a dashboard plan might show

```text
main · Review the workflow planner · Completed 1/4 · Running 1 · Blocked 0 · Revision 3
  codex-flow next --plan .workbench/plan.json
0123456789abcdef · Review tests · Completed 0/3 · Running 0 · Blocked 1 · Revision 2
  codex-flow next --plan .workbench/plans/0123456789abcdef.json
```

Run the printed command in the **same working directory** where you ran
`plans`. It carries the selected project, plan and any explicit `--lang`
option. Plan titles keep their original language. Review local paths before
sharing terminal output.

When writing commands by hand, resolve relative `--plan` and `--state`
paths from your working directory. The `init --output` command creates a
file inside the project selected by `--root`. For another project or a
custom output path, use the `next_command` in the initialization result
when available.

If a plan or its adjacent progress file already exists, `init` leaves both
alone. The suggested command for a separate review picks a fresh name
under `.workbench/plans/` so you can find it here and on the local board.
If progress is locked, wait for the writer to finish and retry.

## Reopen a copy on the board

Open the plan menu at the top of the board and choose a title marked with
**·**. Each copy has independent progress. The address ends in
`#plan=0123456789abcdef` for the example above. Match the full key to the
terminal listing, or choose **Copy CLI command** on the selected board.
After restarting the server, open the new local address and use the menu again.

If you run from the extracted ZIP, stay in the extracted directory. Use
the full project path, such as `C:/projects/my-project` on Windows. Replace
the example key with the one from the first command.

```sh
python -m workbench plans --root "/path/to/my-project"
python -m workbench next --plan "/path/to/my-project/.workbench/plans/0123456789abcdef.json"
```

The dashboard uses the same directory for **Save as new plan**, even when
`serve --root` also specifies a custom `--plan` or `--state`. Those explicit
paths still refer to the original plan and state. Relative arguments are
resolved from the directory where you started the server. Copies saved by
older versions may be in that directory's `.workbench/plans/` instead.

## What gets listed

The selected directory defaults to the current directory. The main
[plan](plan-format.md) at `.workbench/plan.json` appears first when available.
Dashboard plans follow in key order. Each filename in `.workbench/plans/`
must contain exactly 16 lowercase hexadecimal digits followed by `.json`.
The command never searches parent directories, scans subfolders for plans,
or falls back to the bundled demo.

Each plan uses the adjacent state file with the suffix `.state.json`.
Missing state means revision zero, with all tasks pending. The command
creates no files, starts no tasks and makes no network requests.

## JSON and skipped entries

```sh
codex-flow plans --root . --json
```

The result has a `plans` array and a `skipped` count. Each row has `key`,
project-relative `path`, display `title`, state `revision`, task counts
(`completed`, `total`, `running`, `blocked`) and `batch`. The batch contains
task IDs in scheduler order and can be empty. An empty project returns
`{"plans": [], "skipped": 0}`.

Check `skipped` before relying on the list. A damaged plan, mismatched state
or unreadable file omits that plan and adds one to the count. An unsafe or
inaccessible directory counts once. Use real directories and regular files
without symbolic links, hard links or Windows reparse points. Check the
main plan with [the offline doctor](doctor.md) and back up any saved state
before repairing a plan.

To bound the scan, the command skips the saved-plans directory as a unit if
it contains more than 16,384 entries. Otherwise it checks the first 256
matching filenames in sorted order and counts each additional match as
skipped. Individual plan and state files are limited to 8 MiB each.

Both output formats omit goals, task details, notes, evidence, history and
raw errors. The command skips plans with terminal controls in their titles,
replaces words containing slashes or backslashes with an ellipsis and limits
display titles to 80 characters. Review titles and task IDs before sharing.
