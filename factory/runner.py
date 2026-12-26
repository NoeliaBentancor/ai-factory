"""Ejecución segura de comandos de test. Sin shell, con timeout."""

from __future__ import annotations

import json
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass
class RunResult:
    command: list[str]
    returncode: int
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.timed_out

    @property
    def output(self) -> str:
        return (self.stdout + self.stderr).strip()


def run_command(command: list[str], cwd: Path, timeout: int = 120) -> RunResult:
    """Corre `command` (lista, nunca shell) en `cwd` y captura la salida."""
    try:
        proc = subprocess.run(
            command, cwd=str(cwd), capture_output=True, text=True,
            timeout=timeout, shell=False,
        )
        return RunResult(command, proc.returncode, proc.stdout, proc.stderr)
    except subprocess.TimeoutExpired:
        return RunResult(command, -1, "", f"Timeout tras {timeout}s", timed_out=True)
    except OSError as exc:
        return RunResult(command, -1, "", f"No se pudo ejecutar: {exc}")


def detect_test_command(project: Path) -> list[str] | None:
    """Detecta el comando de test según el tipo de proyecto."""
    if (project / "pyproject.toml").is_file() or (project / "pytest.ini").is_file() \
            or (project / "tests").is_dir():
        return ["python3", "-m", "pytest", "-q"]
    package_json = project / "package.json"
    if package_json.is_file():
        try:
            scripts = json.loads(package_json.read_text()).get("scripts", {})
            if scripts.get("test") and "no test specified" not in scripts["test"]:
                return ["npm", "test", "--silent"]
        except (json.JSONDecodeError, OSError):
            pass
    return None
