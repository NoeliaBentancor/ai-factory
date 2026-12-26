"""Loops de agentes: BuildLoop (plan→code→test→review→fix) y ReviewLoop.

Cada iteración deja un checkpoint en `<project>/.factory/`:
  - log.jsonl   : una línea por evento
  - state.json  : estado final / en curso (para `factory status`)
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import agents
from .config import Config
from .project import apply_changes
from .runner import RunResult, detect_test_command, run_command


@dataclass
class LoopResult:
    success: bool
    iterations: int
    reason: str
    plan: list[str] = field(default_factory=list)
    history: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {"success": self.success, "iterations": self.iterations,
                "reason": self.reason, "plan": self.plan, "history": self.history}


def _signature(text: str) -> str:
    """Firma estable de un error: para detectar bucles sin progreso."""
    lines = sorted({ln.strip() for ln in text.splitlines() if ln.strip() and not ln[0].isdigit()})
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()[:12]


class _Checkpoint:
    def __init__(self, project: Path, task: str):
        self.dir = project / ".factory"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.task = task
        self.events: list[dict] = []

    def log(self, event: str, **data) -> None:
        record = {"ts": datetime.now(timezone.utc).isoformat(), "event": event, **data}
        self.events.append(record)
        with (self.dir / "log.jsonl").open("a") as fh:
            fh.write(json.dumps(record) + "\n")

    def save_state(self, result: LoopResult) -> None:
        state = {"task": self.task, **result.to_dict()}
        (self.dir / "state.json").write_text(json.dumps(state, indent=2))


class BuildLoop:
    """Loop principal: planear, implementar, testear, revisar, corregir."""

    def __init__(self, client, config: Config, model: str | None = None):
        self.client = client
        self.config = config
        self.model = model or config.default_model

    def run(self, task: str, project: Path, max_iterations: int | None = None) -> LoopResult:
        max_iter = max_iterations or self.config.loops["max_iterations"]
        max_same = self.config.loops["max_same_error"]
        ckpt = _Checkpoint(project, task)
        ckpt.log("loop_start", model=self.model, max_iterations=max_iter)

        planned = agents.plan(self.client, self.model, task,
                              retries=self.config.loops["plan_retries"])
        ckpt.log("plan", subtasks=planned.subtasks)
        plan_text = "\n".join(f"- {s}" for s in planned.subtasks)

        history: list[dict] = []
        last_signature, repeats = "", 0
        feedback = ""

        for iteration in range(1, max_iter + 1):
            ckpt.log("iteration_start", iteration=iteration)
            changes = agents.code(self.client, self.model, task, plan_text, feedback)
            if not changes:
                feedback = "The model did not return valid files JSON. Reply ONLY with the JSON object."
                history.append({"iteration": iteration, "outcome": "no_files"})
                ckpt.log("coder_no_files", iteration=iteration)
                continue

            written, rejected = apply_changes(project, changes)
            ckpt.log("files_written", iteration=iteration, written=written, rejected=rejected)

            test_cmd = detect_test_command(project)
            test_result: RunResult | None = None
            if test_cmd:
                test_result = run_command(test_cmd, project,
                                          timeout=self.config.loops["test_timeout"])
                ckpt.log("tests", iteration=iteration, command=test_cmd,
                         ok=test_result.ok, output=test_result.output[-2000:])
            else:
                ckpt.log("tests_skipped", iteration=iteration, reason="no test command detected")

            review = agents.review(self.client, self.model, project)
            ckpt.log("review", iteration=iteration, issues=review.issues)

            if test_result is None or test_result.ok:
                if review.ok:
                    result = LoopResult(True, iteration, "tests passed and review clean",
                                        planned.subtasks, history)
                    ckpt.log("loop_success", iteration=iteration)
                    ckpt.save_state(result)
                    return result
                feedback = "Tests passed but the reviewer found issues:\n- " + "\n- ".join(review.issues)
                outcome, signature = "review_issues", _signature(feedback)
            else:
                feedback = f"Tests failed ({' '.join(test_cmd)}):\n{test_result.output[-3000:]}"
                outcome, signature = "tests_failed", _signature(test_result.output)

            repeats = repeats + 1 if signature == last_signature else 1
            last_signature = signature
            history.append({"iteration": iteration, "outcome": outcome, "signature": signature})
            if repeats >= max_same:
                result = LoopResult(False, iteration, f"stuck: same error repeated {repeats}x",
                                    planned.subtasks, history)
                ckpt.log("loop_stuck", iteration=iteration)
                ckpt.save_state(result)
                return result

        result = LoopResult(False, max_iter, f"max_iterations ({max_iter}) reached",
                            planned.subtasks, history)
        ckpt.log("loop_exhausted")
        ckpt.save_state(result)
        return result


class ReviewLoop:
    """Revisa un proyecto existente sin modificarlo."""

    def __init__(self, client, config: Config, model: str | None = None):
        self.client = client
        self.config = config
        self.model = model or config.default_model

    def run(self, project: Path) -> agents.Review:
        return agents.review(self.client, self.model, project)
