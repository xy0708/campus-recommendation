"""Portable entry point; --deepseek reuses this user's official Claude/DeepSeek config."""
import sys,os
from pathlib import Path
ROOT=Path(__file__).resolve().parent
sys.path[:0]=[str(ROOT/'.deps'),str(ROOT)]
os.chdir(ROOT)
if '--deepseek' in sys.argv:os.environ['LLM_IMPORT_CLAUDE']='1'
from app.main import app
import uvicorn
uvicorn.run(app,host='127.0.0.1',port=8000)
