"""Roles de agentes: prompts + parseo robusto de JSON de salida."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

PLANNER_PROMPT = """You are the PLANNER agent of a local code factory.
Decompose the user's task into 2-5 small, ordered, concrete subtasks.
Reply with ONLY a JSON object: {"subtasks": ["...", "..."]}
No markdown, no commentary."""

CODER_PROMPT = """You are the CODER agent of a local code factory.
Implement the task by writing complete files. Reply with ONLY a JSON object:
{"files": [{"path": "relative/path.py", "content": "full file content"}]}
Rules: paths must be relative (never ../ or absolute), never write .env or .git.
Include tests when the task mentions them. Keep code simple and runnable.
No markdown, no commentary outside the JSON."""

REVIEWER_PROMPT = """You are the REVIEWER agent of a local code factory.
Review the files provided. Look for bugs, missing tests, security issues and
clearly broken code. Reply with ONLY a JSON object:
{"issues": ["short description of each real issue"]}
Use an empty list when the code looks fine. Do not invent style nitpicks.
No markdown, no commentary."""

SPEC_PROMPT = """You are the SPEC agent of a local code factory.
Turn the user's idea into a concrete, buildable specification in Markdown.
Use exactly these sections: # Title, ## Goal, ## Scope (in / out),
## Acceptance criteria, ## Design (files, data, interfaces),
## Edge cases, ## Tests, ## Open questions.
Be specific and implementation-ready. Do not write code files.
Reply with ONLY the Markdown spec, no preamble."""

_JSON_BLOCK = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL)


def extract_json(text: str) -> dict | None:
    """Extrae el primer objeto JSON de una respuesta, tolerando fences/ruido."""
    candidates = _JSON_BLOCK.findall(text)
    candidates.append(text)
    for cand in candidates:
        start, end = cand.find("{"), cand.rfind("}")
        if start == -1 or end <= start:
            continue
        try:
            parsed = json.loads(cand[start:end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            continue
    return None


@dataclass
class PlannedTask:
    subtasks: list[str] = field(default_factory=list)


@dataclass
class FileChange:
    path: str
    content: str


@dataclass
class Review:
    issues: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.issues


def specify(client, model: str, task: str, context: str = "") -> str:
    """Genera una spec en Markdown (solo planificación, sin escribir código)."""
    user = f"Idea:\n{task}"
    if context:
        user += f"\n\nExisting project context:\n{context}"
    result = client.chat(
        [{"role": "system", "content": SPEC_PROMPT},
         {"role": "user", "content": user}], model).content
    return result.strip()


def plan(client, model: str, task: str, retries: int = 1) -> PlannedTask:
    messages = [
        {"role": "system", "content": PLANNER_PROMPT},
        {"role": "user", "content": f"Task:\n{task}"},
    ]
    for _ in range(retries + 1):
        parsed = extract_json(client.chat(messages, model).content)
        if parsed and isinstance(parsed.get("subtasks"), list) and parsed["subtasks"]:
            return PlannedTask(subtasks=[str(s) for s in parsed["subtasks"]])
        messages.append({"role": "user", "content": "Reply with ONLY the JSON object."})
    return PlannedTask(subtasks=[task])  # fallback: la tarea cruda


def code(client, model: str, task: str, plan_text: str,
         feedback: str = "") -> list[FileChange]:
    user = f"Task:\n{task}\n\nPlan:\n{plan_text}"
    if feedback:
        user += f"\n\nPrevious attempt failed — fix this:\n{feedback}"
    result = extract_json(client.chat(
        [{"role": "system", "content": CODER_PROMPT},
         {"role": "user", "content": user}], model).content)
    if not result or not isinstance(result.get("files"), list):
        return []
    changes = []
    for item in result["files"]:
        if isinstance(item, dict) and item.get("path") and isinstance(item.get("content"), str):
            changes.append(FileChange(path=str(item["path"]), content=item["content"]))
    return changes


def review(client, model: str, project: Path) -> Review:
    snapshot = []
    for path in sorted(project.rglob("*")):
        if path.is_file() and ".git" not in path.parts and ".factory" not in path.parts \
                and "__pycache__" not in path.parts and path.suffix in {".py", ".js", ".json", ".md", ".toml"}:
            try:
                snapshot.append(f"--- {path.relative_to(project)} ---\n{path.read_text()[:4000]}")
            except OSError:
                continue
    if not snapshot:
        return Review(issues=["No se encontraron archivos revisables."])
    result = extract_json(client.chat(
        [{"role": "system", "content": REVIEWER_PROMPT},
         {"role": "user", "content": "\n\n".join(snapshot)[:30000]}], model).content)
    if not result:
        return Review(issues=["El revisor no devolvió JSON válido."])
    return Review(issues=[str(i) for i in result.get("issues", []) if i])
