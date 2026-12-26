from factory.runner import run_command, detect_test_command
from factory.project import scaffold


def test_run_command_ok_and_failure(tmp_path):
    ok = run_command(["python3", "-c", "print('hola')"], tmp_path)
    assert ok.ok and "hola" in ok.stdout
    bad = run_command(["python3", "-c", "import sys; sys.exit(3)"], tmp_path)
    assert not bad.ok and bad.returncode == 3


def test_detect_test_command(tmp_path):
    assert detect_test_command(scaffold("py", "python", tmp_path)) == ["python3", "-m", "pytest", "-q"]
    assert detect_test_command(scaffold("js", "node", tmp_path)) == ["npm", "test", "--silent"]
    assert detect_test_command(tmp_path) is None
