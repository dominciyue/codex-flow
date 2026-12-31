# Save only the requested review

Use the installed CLI for persistent operations. If unavailable, return the proposed review in chat and say what remains unsaved. Keep the requested root, plan and state explicit throughout.

1. Check `codex-flow plans --lang en --json` and inspect the chosen plan. For an expressly requested new review, preview with `codex-flow init --changed --preview`. Check coverage before `codex-flow init --changed`. Never overwrite another plan. Recheck the saved scope.
2. For an existing plan use `codex-flow status` and `codex-flow next --json`. Stop on a demo, mismatched scope, stale review or changed evidence. Use `codex-flow brief --batch` for ready checks. The user can record verified replies with `codex-flow record`. Never mark a task complete just because an agent replied. For an explicitly approved completion only, start a ready review with `codex-flow start TASK`, then use `codex-flow finish TASK --note TEXT --evidence REF`. Skip start if already running.
3. Attach a verified issue with `codex-flow finding TASK --title TITLE --impact high --signal confirmed --citation 1 --revision R`. Replace all example values. Impact is high, medium or low. Signal is confirmed, uncertain or refuted. Citation numbers are one-based within that completed task. Reuse the same precise title across tasks for the same issue. A new or changed source retires the old decision.
4. Read `codex-flow findings --json` for IDs, suggestions and the new revision. Use `codex-flow decide ID VERDICT --reason TEXT --revision R` only for a decision and reason supplied or explicitly endorsed by the user. Valid choices are now, later, verify and skip. A fix needs a confirmed source. Recheck on revision conflicts.
5. When requested, write a new local file with `codex-flow report --format html --out NEW.html`. Check the export and mention that it includes historical notes. Sharing or posting it requires separate authorization.

Pass paths and text as separate literal arguments. Never turn a reply into shell code. If an operation fails, report the last verified revision and any saved progress before retrying.
