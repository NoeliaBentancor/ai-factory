from factory.agents import extract_json, plan, code, specify
from factory.ollama import MockClient


def test_extract_json_plain_and_fenced():
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('Sure!\n```json\n{"a": 1}\n```\nDone') == {"a": 1}
    assert extract_json("sin json") is None
    assert extract_json('[1, 2]') is None  # solo objetos dict


def test_mock_specify():
    spec = specify(MockClient(), "mock", "archivo por día")
    assert spec.startswith("# ") and "## Acceptance criteria" in spec
    assert "archivo por día" in spec


def test_mock_plan_and_code():
    client = MockClient()
    planned = plan(client, "mock", "hacer algo")
    assert planned.subtasks
    changes = code(client, "mock", "hacer algo", "- paso 1")
    paths = {c.path for c in changes}
    assert "app.py" in paths and "tests/test_app.py" in paths
