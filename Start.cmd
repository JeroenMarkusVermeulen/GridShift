@echo off
cd /d "%~dp0"
python -c "import fastapi,uvicorn,pydantic; assert pydantic.VERSION.startswith('2.')" || python -m pip install -r requirements.txt
start "" http://127.0.0.1:8741/
python server.py
pause
