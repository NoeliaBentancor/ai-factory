---
name: loop
description: Run the AI Factory build loop (plan -> code -> test -> review -> fix) on a task until tests pass and review is clean, or it is stuck / out of iterations. Use when the user asks to build or implement a task in a project, run the loop, fix code until tests pass, or review an existing project without modifying it.
---

# Loop

The loop is the deterministic `factory build` CLI (`factory/loops.py`:
`BuildLoop` / `ReviewLoop`), not a prompt you re-implement. Prefer it:
it owns the anti-stuck detection, safe writes, and test-command
detection. Do not shell out to arbitrary model-proposed commands.

## 1. Preflight

- Project must exist. If it does not, scaffold it first:

  ```bash
  uv run factory new <name> --type python|node --dir <parent>
  ```

- Unless the user asked for `--mock`, check health first:

  ```bash
  uv run factory doctor
  ```

  If Ollama / the default model is down, tell the user and ask whether
  to start Ollama or run with `--mock` — never silently substitute
  `--mock` for a real run.
- If the project has a `SPEC.md`, read it first and fold its Goal and
  Acceptance criteria into the task string (the CLI takes a task
  string, not a spec file).

## 2. Run the loop

```bash
uv run factory build "<task>" --project <dir> --max-iterations 5 [--model <model>] [--mock]
```

- Default `--max-iterations 5` (from `config/default.json`). Pass the
  task as one quoted argument.
- Success means **both**: the detected test command passed
  (`python3 -m pytest -q` / `npm test`) **and** the reviewer found no
  issues. Exit code 0 = success, 1 = failure.

## 3. Report from the checkpoint, not from memory

Read `<project>/.factory/state.json` (and `log.jsonl` if needed) and
report: success/failure, iterations used, `reason`, and the plan.

On failure, stop — do not restart the loop blindly:

- `stuck: same error repeated Nx` — the same error signature hit
  `max_same_error` (default 2). Surface the repeated error; suggest
  narrowing the task, fixing the test command, or editing by hand.
- `max_iterations (N) reached` — suggest raising `--max-iterations`
  only if the last iterations were making progress.

## 4. Review-only / status

```bash
uv run factory review --project <dir> [--mock]   # read-only, no writes
uv run factory status --project <dir>            # last .factory/state.json
```

## Fallback (no `factory` CLI available)

Only then run the loop yourself, with the same rules: plan 2-5
subtasks, implement, run only the detected test command, self-review
for bugs/missing tests/security, feed failures back as feedback, max
5 iterations, and stop if the same error repeats twice. Write inside
the project only; never write `.env` or `.git/`.
