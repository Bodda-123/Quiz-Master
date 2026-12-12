# Quiz-Master

Flask-based educational quiz system with admin and taker accounts, quiz and question management, automatic marking, progress saving, answer review, and filtered CSV reports.

## Local setup

Use Python 3.11 or newer.

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
flask --app run db upgrade
```

Set environment variables SECRET_KEY (a long random value), ADMIN_EMAIL, and ADMIN_PASSWORD (at least 12 characters). ADMIN_USERNAME is optional.

```bash
python seed.py
python run.py
```

Open http://127.0.0.1:5000. Register a separate taker account.

## PythonAnywhere deployment

Clone the production-ready branch, create a virtual environment and install requirements. Set a persistent SECRET_KEY and COOKIE_SECURE=1 in the hosting environment before initializing the app. Run the migration and seed commands with administrator credentials supplied through environment variables. Set the web application's virtual environment and WSGI entry point to import app from run as application (add the repository directory to sys.path). Reload and test using HTTPS. Use the new quizmaster.db, not the old tracked app.db.

## Scope

This implementation retains Flask/Jinja and SQLite. The phase-one report describes additional planned features and a different technology stack. Timer, question editing, taker editing, and publishing are not implemented in this branch. Performance and concurrency targets have not been verified.

## Verification

Run python -m unittest discover -s tests before publishing. Use a clean test database. Never publish real student data or share production administrator credentials.
