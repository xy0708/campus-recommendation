"""Portable entry point; --deepseek reuses this user's official Claude/DeepSeek config."""
import sys,os
import argparse
import errno
from importlib.util import find_spec
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'.deps'),str(ROOT)]
os.chdir(ROOT)

def check_environment():
    if sys.version_info < (3, 10):
        raise SystemExit('Python 3.10 or newer is required.')
    missing = [name for name in ('numpy', 'fastapi', 'uvicorn') if find_spec(name) is None]
    if missing:
        raise SystemExit('Missing dependencies: ' + ', '.join(missing)
                         + '\nRun: python -m pip install -r requirements-dev.txt')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--deepseek', action='store_true')
    parser.add_argument('--port', default=os.getenv('CAMPUS_PORT', '8000'))
    args = parser.parse_args()
    try:
        port = int(args.port)
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        parser.error('port must be an integer between 1 and 65535')
    check_environment()
    if args.check:
        print('Python and application dependencies are ready.')
        return
    if args.deepseek:
        os.environ['LLM_IMPORT_CLAUDE'] = '1'
    from app.main import app
    import uvicorn
    # Bind the actual serving socket once so the port check cannot race startup.
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        try:
            listener.bind(('127.0.0.1', port))
        except OSError as exc:
            if exc.errno == errno.EADDRINUSE or getattr(exc, 'winerror', None) == 10048:
                raise SystemExit(f'Port {port} is in use. Try: python run.py --port {port + 1 if port < 65535 else 8000}') from None
            raise
        config = uvicorn.Config(app, host='127.0.0.1', port=port)
        uvicorn.Server(config).run(sockets=[listener])


if __name__ == '__main__':
    main()
