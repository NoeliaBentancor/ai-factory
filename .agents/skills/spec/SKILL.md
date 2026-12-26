---
name: spec
description: Turn an idea or task into an implementation-ready SPEC.md without writing code. Use when the user asks for a spec, specification, SPEC.md, or to plan before building, or when a task needs acceptance criteria and design decisions before implementation.
---

# Spec

Produce a spec only. Do **not** write code files, run the build loop, or
start implementing — hand off to the `loop` skill if the user then asks
to build it.

## 1. Resolve the project

- Default project: the current working directory, if it looks like a
  project (has `pyproject.toml`, `package.json`, or source files).
- Otherwise use the `--project` directory the user gave. If there is no
  existing project and none was given, write `SPEC.md` in the current
  directory and say so.

## 2. Generate it

Prefer the AI Factory CLI when this repo is available — it gathers the
project file list as context and writes safely inside the project:

```bash
uv run factory spec "<task>" --project <dir> [--output SPEC.md] [--mock]
```

- `--output` must be relative and inside the project (default `SPEC.md`).
  Never write to `.env`, `.git/`, or outside the project.
- Use `--mock` only when the user asks for a dry run / no Ollama.

If the CLI is unavailable, write the spec yourself: first list the
project's files (excluding `.git`, `.venv`, `node_modules`, `.factory`,
`__pycache__`, `.pytest_cache`), then write the spec using that context.

## 3. Required shape

Exactly these sections, in this order, in the file (no preamble):

```markdown
# <Title>

## Goal

## Scope

- In:
- Out:

## Acceptance criteria

- [ ] ...

## Design

Files, data, and interfaces to create or change.

## Edge cases

## Tests

## Open questions
```

Be specific and implementation-ready: name concrete files/functions,
state inputs/outputs, and make every acceptance criterion checkable.
Put genuine unknowns under `## Open questions` instead of inventing
decisions. Do not include code files.

## 4. Report

Confirm the path written and summarize Goal + Acceptance criteria in a
few lines. Stop there unless the user asks to build it.
