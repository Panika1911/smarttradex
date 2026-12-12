@echo off
REM SmartTradeX backend (Windows). First run creates a virtual environment and installs packages.
cd /d %~dp0backend
if not exist .venv (
  python -m venv .venv
  call .venv\Scripts\activate
  pip install -r requirements.txt
) else (
  call .venv\Scripts\activate
)
if not exist .env copy .env.example .env
python seed.py
uvicorn main:app --reload --port 8000
