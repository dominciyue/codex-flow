# Codex Flow plan format

A plan is a UTF-8 JSON object with `title`, `goal`, `max_parallel` (1–6), and a non-empty `tasks` array. Each task has a unique kebab-case `id` (lowercase, 1–48 characters), unique `title`, `objective`, `role`, `depends_on`, `reads`, `writes`, and non-empty `acceptance` strings. Roles are `explore`, `build`, `verify`, and `research`.

## Minimal complete example

```json
{
  "title": "Scheduling review",
  "goal": "Check parallel scheduling and its tests",
  "language": "en",
  "max_parallel": 2,
  "tasks": [
    {
      "id": "inspect",
      "title": "Inspect scheduling",
      "objective": "Trace file conflicts in the scheduler",
      "role": "explore",
      "depends_on": [],
      "reads": ["workbench/planner.py", "tests/test_planner.py"],
      "writes": [],
      "acceptance": ["Cite one conflict rule and the test covering it"]
    }
  ]
}
```

Run `codex-flow check --plan examples/review.en.json` from a checkout to try a four-task plan. The optional `language` field selects English (`en`) or Chinese (`zh`) for generated briefs and reports. If omitted, a title with Chinese characters selects Chinese. The browser language is independent.

The JSON Schema is an IDE aid, not the complete validator. Runtime validation additionally rejects duplicate task titles, unknown dependencies, dependency cycles, and duplicate paths case-insensitively. It requires `build` tasks to write at least one path and all other roles to write none. Paths are workspace-relative forward-slash paths: no absolute paths, drive letters, backslashes, colons, control characters, wildcards, reserved Windows device names, or components ending in dot/space. These restrictions apply cross-platform for portable plans.

`depends_on` controls ordering and may create parallel waves. A read-only task has empty `writes`; a build task must declare writes. At runtime, a task writing a path conflicts with another task reading or writing the same path or a descendant/ancestor path (case-insensitive). Read/read overlap is allowed. Runtime scheduling also applies `max_parallel`, and may report conflicts among otherwise independent tasks.

Completion state is separate from the plan. A finished task requires a non-empty note and evidence string list; evidence should contain reproducible commands and `file:line` or symbol references. Runtime rules such as scheduling, conflict detection, state fingerprints, optimistic revisions, and reopen descendant resets cannot be expressed fully in JSON Schema.

Unknown object fields are preserved as compatibility extensions (`additionalProperties: true`); consumers should ignore fields they do not understand. No public repository URL or machine-specific path is required.
