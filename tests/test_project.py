import pytest

from factory.project import scaffold, safe_target, apply_changes
from factory.agents import FileChange


def test_scaffold_python_and_node(tmp_path):
    py = scaffold("mi-app", "python", tmp_path)
    assert (py / "main.py").is_file() and (py / "tests" / "test_main.py").is_file()
    node = scaffold("web", "node", tmp_path)
    assert (node / "package.json").is_file() and (node / "index.js").is_file()
    with pytest.raises(FileExistsError):
        scaffold("mi-app", "python", tmp_path)
    with pytest.raises(ValueError):
        scaffold("x", "rust", tmp_path)


def test_safe_target_blocks_escapes(tmp_path):
    assert safe_target(tmp_path, "src/app.py") is not None
    assert safe_target(tmp_path, "../escape.py") is None
    assert safe_target(tmp_path, "/etc/passwd") is None
    assert safe_target(tmp_path, ".env") is None
    assert safe_target(tmp_path, ".git/config") is None


def test_apply_changes_reports_rejected(tmp_path):
    written, rejected = apply_changes(tmp_path, [
        FileChange("ok.py", "x = 1\n"), FileChange("../evil.py", "bad"),
    ])
    assert written == ["ok.py"] and rejected == ["../evil.py"]
    assert (tmp_path / "ok.py").read_text() == "x = 1\n"
