"""Scaffolding de proyectos y escritura segura de archivos del coder."""

from __future__ import annotations

from pathlib import Path

from .agents import FileChange

_FORBIDDEN_PARTS = {".git", ".factory", ".venv", "node_modules", "__pycache__"}
_FORBIDDEN_FILES = {".env"}


def safe_target(project: Path, rel_path: str) -> Path | None:
    """Resuelve `rel_path` dentro de `project`; None si intenta escapar."""
    if not rel_path or Path(rel_path).is_absolute() or ".." in Path(rel_path).parts:
        return None
    if Path(rel_path).name in _FORBIDDEN_FILES or set(Path(rel_path).parts) & _FORBIDDEN_PARTS:
        return None
    target = (project / rel_path).resolve()
    if project.resolve() not in target.parents and target != project.resolve():
        return None
    return target


def apply_changes(project: Path, changes: list[FileChange]) -> tuple[list[str], list[str]]:
    """Escribe cambios; devuelve (escritos, rechazados)."""
    written, rejected = [], []
    for change in changes:
        target = safe_target(project, change.path)
        if target is None:
            rejected.append(change.path)
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(change.content)
        written.append(change.path)
    return written, rejected


def _python_template(name: str) -> dict[str, str]:
    return {
        "README.md": f"# {name}\n\nGenerado por la AI Factory v1.\n",
        "pyproject.toml": (
            "[project]\n"
            f'name = "{name}"\n'
            'version = "0.1.0"\n'
            'requires-python = ">=3.11"\n'
            "dependencies = []\n"
        ),
        "main.py": '"""Punto de entrada. Completado por el loop de la factory."""\n\n\ndef main() -> None:\n    print("Hola desde ' + name + '")\n\n\nif __name__ == "__main__":\n    main()\n',
        "tests/test_main.py": "def test_placeholder():\n    assert True\n",
        ".gitignore": "__pycache__/\n.venv/\n.pytest_cache/\n.factory/\n",
    }


def _node_template(name: str) -> dict[str, str]:
    return {
        "README.md": f"# {name}\n\nGenerado por la AI Factory v1.\n",
        "package.json": json_dumps(name),
        "index.js": "console.log('Hola desde " + name + "');\n",
        "test/app.test.js": "const { test } = require('node:test');\ntest('placeholder', () => {});\n",
        ".gitignore": "node_modules/\n.factory/\n",
    }


def json_dumps(name: str) -> str:
    import json
    return json.dumps({
        "name": name, "version": "0.1.0", "type": "commonjs",
        "scripts": {"start": "node index.js", "test": "node --test"},
    }, indent=2) + "\n"


def scaffold(name: str, project_type: str, parent: Path) -> Path:
    """Crea un proyecto nuevo en `parent/<name>`. Devuelve su Path."""
    if not name or "/" in name or name.startswith("."):
        raise ValueError(f"Nombre de proyecto inválido: {name!r}")
    project = parent / name
    if project.exists():
        raise FileExistsError(f"Ya existe: {project}")
    files = {"python": _python_template, "node": _node_template}.get(project_type)
    if files is None:
        raise ValueError(f"Tipo no soportado: {project_type!r} (python|node)")
    for rel, content in files(name).items():
        target = project / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content)
    return project
