# Warehouse Order Tracker (FastAPI + Flask + MongoDB)
Roles: admin (all), staff (create, edit, update status), viewer (read only).

## Run locally (project root, PowerShell)
    python -m venv venv
    venv\Scripts\activate
    pip install --no-cache-dir -r backend/requirements.txt -r frontend/requirements.txt
    copy backend\.env.example backend\.env
    copy frontend\.env.example frontend\.env
    cd backend
    python seed.py                         (demo users and 30 orders; users admin/staff/viewer, passwords admin123/staff123/viewer123)
    uvicorn app.main:app --port 8000

Second terminal (project root):

    venv\Scripts\activate
    cd frontend
    python app.py

Open http://localhost:5000 . API docs: http://localhost:8000/docs
For deployment see section 11 of the report.
