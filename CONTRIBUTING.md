# Contributor checks

Use Windows and Python 3.13. Run setup.bat first. For matching versions use backend/constraints-windows-py313.txt as pip constraints. From the repository root in PowerShell run

```powershell
.venv\Scripts\python -m pip install coverage playwright ruff pip-audit
npm.cmd run build --prefix frontend
.venv\Scripts\python -m coverage run --source=backend/app -m pytest backend/tests -q
.venv\Scripts\python -m coverage report -m
.venv\Scripts\python tools/browser_smoke.py
.venv\Scripts\python tools/history_scan.py
.venv\Scripts\ruff check backend tools --select F401,F821,F841
.venv\Scripts\ruff format --check tools backend/tests/test_boundaries.py
npm.cmd audit --prefix frontend
.venv\Scripts\pip-audit -r backend/requirements.txt
```

Use Edge for the browser check. Inspect screenshots for sensitive information before staging. Never use owner credentials in CI. Keep integration fixtures separate from live operation and never issue a real upload in a test. Store media outside Git and check the license of every asset.
