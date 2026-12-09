# EZShift — Run Locally

**Requirements:** Python and Node.js (with npm). The commands below use Windows PowerShell and start from the repository root.

## 1. Start the backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Remove-Item Env:DATABASE_URL -ErrorAction SilentlyContinue
$env:EZSHIFT_JWT_SECRET = python -c "import secrets; print(secrets.token_urlsafe(48))"
python -m uvicorn main:app --reload
```

Backend: http://127.0.0.1:8000  
API docs: http://127.0.0.1:8000/docs

Leave this terminal running. Clearing `DATABASE_URL` makes the app use its local SQLite database instead of a configured PostgreSQL database.

## 2. Start the frontend

Open a **second** PowerShell terminal at the repository root:

```powershell
cd EZShift
npm ci
npm run dev
```

Open **http://localhost:5173** in your browser.

## 3. First-time login

A fresh local database has no user accounts. In another terminal, enter `backend`, activate `.venv`, and run `python create_manager.py` to create a Manager login. To test the Employee dashboard, add an employee from the Manager dashboard, then run `python create_employee.py` in `backend` to create their linked account.

The local login accounts are separate from the accounts on the live Render website. Do not copy production secrets or database credentials into the project.
