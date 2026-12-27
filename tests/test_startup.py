import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'.deps'), str(ROOT)]
import pytest
import run


def test_missing_dependencies_show_install_command(monkeypatch):
    monkeypatch.setattr(run, 'find_spec', lambda name: None if name == 'uvicorn' else object())
    with pytest.raises(SystemExit, match='Missing dependencies: uvicorn') as error:
        run.check_environment()
    assert 'pip install -r requirements-dev.txt' in str(error.value)


def test_old_python_is_rejected(monkeypatch):
    monkeypatch.setattr(run.sys, 'version_info', (3, 9, 0))
    with pytest.raises(SystemExit, match='Python 3.10'):
        run.check_environment()


def test_check_mode_does_not_start_server(monkeypatch, capsys):
    monkeypatch.setattr(run.sys, 'argv', ['run.py', '--check'])
    monkeypatch.setattr(run, 'find_spec', lambda name: object())
    run.main()
    assert 'dependencies are ready' in capsys.readouterr().out
