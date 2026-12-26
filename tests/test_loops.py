import json

from factory.config import Config
from factory.loops import BuildLoop, _signature
from factory.ollama import MockClient
from factory.project import scaffold


def test_signature_is_stable_for_same_error():
    assert _signature("FAILED test_x\n1 failed") == _signature("FAILED test_x\n1 failed")
    assert _signature("FAILED test_x") != _signature("FAILED test_y")


def test_build_loop_mock_succeeds_and_writes_checkpoint(tmp_path):
    project = scaffold("clima", "python", tmp_path)
    result = BuildLoop(MockClient(), Config.load()).run(
        "una app CLI que convierte Celsius a Fahrenheit, con tests",
        project, max_iterations=3)
    assert result.success, result.reason
    assert result.iterations == 1
    assert (project / "app.py").is_file()
    state = json.loads((project / ".factory" / "state.json").read_text())
    assert state["success"] is True
    assert (project / ".factory" / "log.jsonl").is_file()


class _FailingClient(MockClient):
    """Coder siempre devuelve código roto -> el loop debe detectar 'stuck'."""

    def chat(self, messages, model, **kwargs):
        if "CODER" in messages[0]["content"]:
            return type("R", (), {"content": json.dumps({"files": [
                {"path": "app.py", "content": "def boom():\n    raise RuntimeError('boom')\n"},
                {"path": "tests/test_app.py",
                 "content": "from app import boom\n\ndef test_boom():\n    boom()\n"},
            ]}), "model": "mock", "raw": {}})()
        return super().chat(messages, model, **kwargs)


def test_build_loop_detects_stuck(tmp_path):
    project = scaffold("roto", "python", tmp_path)
    config = Config.load()
    config.loops["max_same_error"] = 2
    result = BuildLoop(_FailingClient(), config).run("algo que falla", project, max_iterations=5)
    assert not result.success
    assert "stuck" in result.reason
    assert result.iterations < 5  # cortó antes de agotar iteraciones
