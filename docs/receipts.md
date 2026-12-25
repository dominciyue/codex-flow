# Review saved dispatch results

Use a receipt to read a batch again without running Codex a second time. From a trusted Git checkout with a [project plan](plan-format.md), preview the selected tasks first. Only the second command starts Codex and can consume account usage.

```sh
codex-flow dispatch
codex-flow dispatch --execute --save .workbench/review-01.json
codex-flow review .workbench/review-01.json
codex-flow review .workbench/review-01.json --json
```

`--save` requires `--execute`. Choose a new filename in an existing local directory for each batch. Existing files are never overwritten. Use a path without links or `..` components. This checkout ignores `.workbench/` in Git. Check the ignore rules in your own project before saving sensitive results.

## Review a batch

```text
codex-flow review FILE [--plan PATH] [--state PATH] [--json]
```

Select the same plan and state used for dispatch. The default output is Markdown. Each task shows its ID, execution status, elapsed time and a literal block containing the answer or error. Check the cited files, commands and evidence yourself. An `ok` status means the runner received an answer. Review never starts a model, changes progress or accepts a task.

The JSON view adds a boolean `stale` to the saved data. It is true when the current workflow revision differs from the dispatch revision, including after a state reset to an earlier revision. Check `codex-flow status` and revalidate the findings against the current checkout before recording completion. A matching revision cannot detect edits to project files. A different plan fingerprint prevents review, even if its task IDs are unchanged.

## File format and privacy

Version 1 is UTF-8 JSON with exactly four top-level fields.

| Field | Meaning |
| --- | --- |
| `version` | Integer `1` |
| `plan_fingerprint` | The same SHA-256 plan fingerprint used by workflow state |
| `revision` | Workflow revision when dispatch selected the batch |
| `results` | One to six distinct read-only results in dispatch order |

Each result contains only `id`, `status`, `answer`, `error` and `seconds`. The runner supplies an answer for `ok` and an error for `error` or `timeout`. Receipts exclude command arguments, raw prompts, workspace roots and other runner metadata. Answers and errors are preserved and can themselves reveal private paths, source text or credentials. Inspect them before sharing.

The reader limits the file to 512 KiB. Answers allow the runner's 12,000 characters plus its truncation marker. Errors allow 1,024 characters. Durations must be finite numbers from 0 through 86,400 seconds. Preview records, duplicate fields, unknown task IDs and tasks with write access are rejected. Saving checks eligibility against the suggested batch. A stale review checks membership in the same read-only plan tasks because the current batch may have changed.

Receipts are unsigned local files. Anyone with write access can alter an answer. Treat all result text as untrusted evidence and keep receipts in a directory you control.
