# Vinayaga Billing

## Quick start (Windows PowerShell)

From the project root, create `.env` and start the database:

```powershell
Copy-Item .env.example .env
# Edit .env and set the required values
docker compose up -d db
```

### Backend

Run these commands in a first terminal from the project root. The setup and migration commands are needed the first time:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py makemigrations core company accounts
python manage.py migrate
python manage.py seed_company
python manage.py runserver
```

When starting the backend again later, activate the environment and run the server:

```powershell
cd backend
.\.venv\Scripts\Activate.ps1
python manage.py runserver
```

### Frontend

Run these commands in a second terminal from the project root:

```powershell
cd frontend
npm install
npm run dev
```

For later starts, run `npm run dev` from the `frontend` directory.
