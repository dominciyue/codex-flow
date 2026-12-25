# Export a task dependency graph

From a checkout, export the sample review plan as a Markdown file for a GitHub issue, pull request, or repository page.

```sh
codex-flow graph --plan examples/review.en.json --format markdown --out review.md
```

## Command

```text
codex-flow graph [--plan PATH] [--state PATH] [--format mermaid|markdown|dot] [--out PATH]
```

Use `--plan` to select a [plan](plan-format.md) and `--state` to select its saved workflow state. If the state file does not exist, the graph shows the initial task statuses. A snapshot from a different plan fails validation. Omit `--out` to print the result to standard output.

| Format | Output |
| --- | --- |
| `mermaid` (default) | Raw Mermaid flowchart source for a diagram editor or an existing Mermaid code block. |
| `markdown` | A fenced Mermaid diagram followed by a task list that stays readable without diagram support. |
| `dot` | Graphviz source. If Graphviz is installed, run `dot -Tsvg review.dot -o review.svg` to render it. |

```sh
codex-flow graph --plan examples/review.en.json
codex-flow graph --plan examples/review.en.json --state review.state.json --format dot --out review.dot
```

## Reading the graph

Each arrow points from a prerequisite to the task that depends on it. Thick outlines and arrows mark one longest dependency chain by task count. The planner breaks ties using plan order. File conflicts and parallel capacity affect scheduling and do not add dependency edges.

Each task shows its ID, status and title. A `pending` task still has unfinished prerequisites. A `ready` task has met them and may still have to wait for a parallel slot or a file conflict to clear. The other statuses are `running`, `blocked` and `done`.

## Sharing an export

The graph omits notes, evidence, event history, objectives and file scopes. Titles are condensed to one line of at most 72 characters. Link-like text, including domain-shaped filenames, can be replaced by an ellipsis. Special characters are escaped or displayed as full-width punctuation where needed. Review task IDs and titles for confidential text before sharing.

## Python

```python
from pathlib import Path
from workbench import core, graph, state

path = Path("examples/review.en.json")
plan = core.read_plan(path)
snapshot = state.load(core.default_state(path), plan)
print(graph.render(plan, snapshot, format="markdown"), end="")
```

`render(plan, snapshot, *, format="mermaid")` accepts the full snapshot returned by `state.load` and returns a newline-terminated string. It leaves both inputs unchanged.
