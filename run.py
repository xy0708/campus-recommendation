"""Portable entry point; --deepseek reuses this user's official Claude/DeepSeek config."""
import sys,os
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
    check_environment()
    if '--check' in sys.argv:
        print('Python and application dependencies are ready.')
        return
    if '--deepseek' in sys.argv:
        os.environ['LLM_IMPORT_CLAUDE'] = '1'
    from app.main import app
    import uvicorn
    uvicorn.run(app, host='127.0.0.1', port=8000)


if __name__ == '__main__':
    main()
