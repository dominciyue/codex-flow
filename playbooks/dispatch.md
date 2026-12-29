# Dispatch read-only Codex tasks

## Preview the batch

Run from the project directory with Python 3.11 or later. Preview works
without a Codex installation and starts no processes.

```sh
codex-flow dispatch --root .
```

The CLI selects read-only tasks from the next scheduled batch. Repeat
`--task ID` to narrow the selection. Check each prompt and command before
adding `--execute` to the same invocation. For execution, point `--root` at
a trusted Git repository root. Run `codex-flow init` there first, or select an
explicit plan with `--plan`. The bundled fallback demo cannot run implicitly.
The CLI keeps the Codex Git check enabled.

If the batch also contains tasks that write files, the default preview lists
their IDs on stderr. Stdout stays a JSON array of read-only tasks. Run
`codex-flow brief --batch` with the same plan and state to review all briefs
for manual assignment. If nothing can start, `dispatch` shows the current
progress or blockers and exits before launching Codex.

## Choose per-run options

The Python API accepts an existing directory and an ordered mapping of
1–6 independent task IDs to complete prompts. Callers select read-only
tasks before passing them to the runner.

```python
from pathlib import Path
from workbench.dispatch import run_batch

briefs = {
    "review": "Review the parser for missing input checks. Cite file and line.",
    "tests": "Identify untested parser branches. Cite file and line.",
}
preview = run_batch(Path.cwd(), briefs)
```

Pass `execute=True` to run the tasks concurrently. The per-task timeout
defaults to 480 seconds and accepts integers from 1 to 600 (`--timeout` on
the CLI). Omit the following keywords to inherit the local Codex settings.

| Python keyword | Argument sent to Codex |
| --- | --- |
| `model` | `--model NAME` for a model identifier such as `org/model-v2` |
| `speed="fast"` | `--service-tier fast` |
| `effort` | `--effort LEVEL` with `low`, `medium`, `high`, `xhigh`, `max`, or `ultra` |

The CLI accepts `--model NAME`, `--speed fast` and `--effort LEVEL`. Use only options supported by
your local Codex installation and model. Invalid runner options raise
`ValueError` before any task starts.

## Execution and results

The runner searches absolute `PATH` directories in order, skipping the
current directory and the task root. POSIX systems require an executable
`codex`. Windows requires a native `codex.exe`. If only a `.cmd`, `.bat`, or
`.ps1` wrapper is available, put the directory containing the native binary
on `PATH`. The runner never invokes a command shell. Other platforms support
preview only.

Each process receives the UTF-8 prompt on stdin and writes its final answer
to a separate temporary file. The command uses `codex exec --sandbox read-only
--no-subagents --ephemeral --no-read-memories --color never`. Read-only
permissions do not provide full process isolation. Execution can use the
network and incur model charges. Review answers before acting on them.

Results retain input order even when tasks finish out of order. Each entry
contains `id`, `status`, `command`, `answer`, `error`, and `seconds`. The CLI
also includes `prompt` in previews. A timed-out task is killed and reported
as `timeout`. Missing executables, launch failures, nonzero exits and empty
answers produce `error`. Other tasks continue independently. Successful
answers have status `ok` and are limited to 12,000 characters plus a
truncation notice. Raw stderr and startup details are omitted.
