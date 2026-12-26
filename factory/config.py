"""Configuración: defaults + config/default.json + env vars. Stdlib only."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULTS: dict = {
    "ollama": {
        "base_url": "http://localhost:11434",
        "default_model": "muse-coder:latest",
        "fallback_model": "muse-glimmer-1.5:30b",
        "timeout": 300,
        "temperature": 0.2,
        "num_ctx": 131072,
    },
    "loops": {
        "max_iterations": 5,
        "max_same_error": 2,
        "test_timeout": 120,
        "plan_retries": 1,
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


@dataclass
class Config:
    ollama: dict = field(default_factory=lambda: dict(DEFAULTS["ollama"]))
    loops: dict = field(default_factory=lambda: dict(DEFAULTS["loops"]))

    @property
    def base_url(self) -> str:
        return os.environ.get("OLLAMA_BASE_URL", self.ollama["base_url"])

    @property
    def default_model(self) -> str:
        return os.environ.get("FACTORY_MODEL", self.ollama["default_model"])

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Config":
        data: dict = json.loads(json.dumps(DEFAULTS))  # deep copy
        if path is None:
            # Buscar config/default.json relativo a este paquete o al cwd.
            candidates = [
                Path(__file__).resolve().parent.parent / "config" / "default.json",
                Path.cwd() / "config" / "default.json",
            ]
            path = next((p for p in candidates if p.is_file()), None)
        if path is not None and Path(path).is_file():
            try:
                data = _deep_merge(data, json.loads(Path(path).read_text()))
            except (json.JSONDecodeError, OSError):
                pass  # config rota -> seguir con defaults
        return cls(ollama=data["ollama"], loops=data["loops"])
