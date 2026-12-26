"""Cliente de Ollama (endpoint OpenAI-compatible) + cliente mock para tests.

Sin dependencias: usa urllib de la stdlib.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field


class OllamaError(RuntimeError):
    pass


@dataclass
class ChatResult:
    content: str
    model: str
    raw: dict = field(default_factory=dict)


class OllamaClient:
    """Cliente mínimo contra http://localhost:11434/v1/chat/completions."""

    def __init__(self, base_url: str = "http://localhost:11434",
                 timeout: int = 300, temperature: float = 0.2,
                 num_ctx: int = 131072):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.temperature = temperature
        self.num_ctx = num_ctx

    def _post(self, path: str, payload: dict) -> dict:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read())
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:500]
            raise OllamaError(f"Ollama HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise OllamaError(
                f"No se pudo contactar a Ollama en {self.base_url} "
                f"({exc.reason}). ¿Está corriendo? `ollama serve`"
            ) from exc

    def health(self) -> bool:
        try:
            req = urllib.request.Request(f"{self.base_url}/api/tags")
            with urllib.request.urlopen(req, timeout=5):
                return True
        except Exception:
            return False

    def list_models(self) -> list[str]:
        try:
            req = urllib.request.Request(f"{self.base_url}/api/tags")
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read())
            return [m.get("name", "") for m in data.get("models", []) if m.get("name")]
        except Exception as exc:
            raise OllamaError(f"No se pudieron listar modelos: {exc}") from exc

    def chat(self, messages: list[dict], model: str, **kwargs) -> ChatResult:
        payload = {
            "model": model,
            "messages": messages,
            "temperature": kwargs.get("temperature", self.temperature),
            "stream": False,
            "options": {"num_ctx": kwargs.get("num_ctx", self.num_ctx)},
        }
        data = self._post("/v1/chat/completions", payload)
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise OllamaError(f"Respuesta inesperada de Ollama: {str(data)[:300]}") from exc
        return ChatResult(content=content, model=data.get("model", model), raw=data)


class MockClient:
    """Cliente determinista: permite correr loops y tests sin GPU ni Ollama.

    Reconoce el rol por el system prompt (PLANNER / CODER / REVIEWER).
    El coder devuelve un proyecto Python mínimo que pasa sus propios tests.
    """

    def __init__(self, *args, **kwargs):
        pass

    def health(self) -> bool:
        return True

    def list_models(self) -> list[str]:
        return ["muse-coder:latest (mock)"]

    def chat(self, messages: list[dict], model: str, **kwargs) -> ChatResult:
        system = next((m["content"] for m in messages if m["role"] == "system"), "")
        user = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")

        if "PLANNER" in system:
            content = json.dumps({
                "subtasks": [
                    "Implementar el módulo principal de la app",
                    "Agregar tests que cubran el caso feliz y un borde",
                    "Documentar el uso en el README",
                ]
            })
        elif "SPEC" in system:
            content = (
                "# Spec (mock)\n\n"
                "## Goal\n\n" + user[:200] + "\n\n"
                "## Scope\n\n- In: el comportamiento pedido.\n- Out: nada fuera de eso.\n\n"
                "## Acceptance criteria\n\n- [ ] Funciona el caso feliz.\n\n"
                "## Design\n\n- Ver proyecto existente.\n\n"
                "## Edge cases\n\n- Entrada vacía.\n\n"
                "## Tests\n\n- Test del caso feliz y del borde.\n\n"
                "## Open questions\n\n- Ninguna.\n"
            )
        elif "REVIEWER" in system:
            content = json.dumps({"issues": []})
        elif "CODER" in system:
            content = json.dumps({
                "files": [
                    {
                        "path": "app.py",
                        "content": (
                            '"""App generada por la AI Factory (mock)."""\n\n'
                            "def celsius_to_fahrenheit(c: float) -> float:\n"
                            "    return c * 9 / 5 + 32\n\n\n"
                            'if __name__ == "__main__":\n'
                            '    print(celsius_to_fahrenheit(0))\n'
                        ),
                    },
                    {
                        "path": "tests/test_app.py",
                        "content": (
                            "from app import celsius_to_fahrenheit\n\n\n"
                            "def test_freezing():\n"
                            "    assert celsius_to_fahrenheit(0) == 32\n\n\n"
                            "def test_boiling():\n"
                            "    assert celsius_to_fahrenheit(100) == 212\n"
                        ),
                    },
                ]
            })
        else:
            content = f"[mock] Recibí: {user[:200]}"
        return ChatResult(content=content, model="mock")
