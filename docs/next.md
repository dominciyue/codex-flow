# Find the next task

Run `codex-flow next` to see progress and the tasks you can start together. The command reads the selected [plan](plan-format.md) and its current state. It never starts tasks, dispatches work or saves a state file.

```text
codex-flow next [--root DIR] [--lang en|zh] [--json] [--plan PATH] [--state PATH]
```

From outside the project, repeat the same `--root` on each command. The default
plan and its progress come from that project. Explicit paths such as `--plan`,
`--state` and `--out` resolve from your current working directory.

```sh
codex-flow next --root ../my-project
codex-flow brief --root ../my-project --batch
codex-flow report --root ../my-project --out handoff.md
```

From a checkout, try the sample review plan.

```sh
codex-flow next --plan examples/review.en.json
```

With no saved state, the initial suggestion looks like this.

```text
Completed 0/4 · Revision 0
Next batch · Review the first task with codex-flow brief using the same plan and state.
- inspect-planner · Trace conflict checks · explore
- inspect-tests · Inspect planner tests · explore
```

To read the first suggested task's full instructions, omit the task ID from `brief`. Repeat any plan and state options so both commands read the same workflow. The selection can change if someone updates the state between commands.

```sh
codex-flow next --plan examples/review.en.json --state review.state.json --lang zh
codex-flow brief --plan examples/review.en.json --state review.state.json --lang zh
```

`--lang zh` selects Simplified Chinese. For example, the first line becomes `已完成 0/4 · 状态版本 0`. Set the same language on `next`, `brief`, `bundle` and `dispatch` for consistent headings. You can also pass it to `status`, `start`, `finish`, `block`, `retry` and `reopen` to translate the reasons in `wait`. Your project's task text stays as written. The built-in demo has both English and Chinese text and shares progress across languages. Without an override, the plan's language applies, with the plan title as a fallback.

## How to read the result

The scheduler considers dependencies, conflicting file scopes and available parallel slots. A task with all dependencies complete may still have to wait. The first applicable row determines what you see.

| Mode | What to do |
| --- | --- |
| `ready` | Review the suggested batch in scheduler order. Other work may already be running. |
| `running` | Check the tasks in progress. No additional task can start right now. |
| `blocked` | Check the local reasons for the listed blockers. Resolve them before retrying. |
| `done` | All tasks are complete. There is no next task. |
| `waiting` | No task was selected. Check unresolved dependencies and file conflicts. |

## JSON and privacy

`--json` returns `mode`, `language`, `revision`, `completed`, `total`, `tasks`, `batch` and `demo`. Check `demo` before using a recommendation in automation. Each selected task contains just `id`, `title`, `role` and `status`. Only `ready` has a nonempty `batch`, an ordered list of IDs. Running and blocked tasks appear in plan order. Both `done` and `waiting` return empty task lists.

Text output shows up to six tasks and shortens titles over 80 characters. JSON keeps all selected tasks. Both formats omit file scopes, notes, evidence, objectives and history. They reject terminal controls in selected titles and replace words containing a slash or backslash with an ellipsis. Review IDs and titles for sensitive content before sharing. A full task brief may include paths, upstream notes and evidence.
