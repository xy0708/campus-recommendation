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


@pytest.mark.parametrize('value', ['0', '65536', 'oops', '3.5'])
def test_invalid_port_is_rejected(monkeypatch, value):
    monkeypatch.setattr(run.sys, 'argv', ['run.py', '--port', value, '--check'])
    with pytest.raises(SystemExit) as error:
        run.main()
    assert error.value.code == 2


def test_configured_port_and_busy_port(monkeypatch):
    import socket
    import uvicorn
    monkeypatch.setenv('CAMPUS_PORT', '8127')
    monkeypatch.setattr(run.sys, 'argv', ['run.py'])
    seen = []
    def serve(server, sockets):
        seen.append((server.config.port, sockets[0].getsockname()[1]))
    monkeypatch.setattr(uvicorn.Server, 'run', serve)
    run.main()
    assert seen == [(8127, 8127)]
    with socket.socket() as busy:
        busy.bind(('127.0.0.1', 0))
        busy.listen()
        port = busy.getsockname()[1]
        monkeypatch.setattr(run.sys, 'argv', ['run.py', '--port', str(port)])
        with pytest.raises(SystemExit, match=f'Port {port} is in use'):
            run.main()
