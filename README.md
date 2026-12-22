# CareerConnect – Professional Job Portal

A Flask-based job portal with seeker, recruiter and admin roles.

## Features
- Registration and login with hashed passwords
- Job search by keyword and location
- Recruiters can create, edit and delete jobs
- Job seekers can apply and track application status
- Recruiters can review applicants and update statuses
- Admin dashboard

## Run locally (Windows)
1. Install Python 3.10 or newer.
2. Open this folder in VS Code.
3. Create and activate a virtual environment:
   ```powershell
   python -m venv venv
   .\venv\Scripts\activate
   ```
4. Install packages:
   ```powershell
   pip install -r requirements.txt
   ```
5. Start the app:
   ```powershell
   python app.py
   ```
6. Open http://127.0.0.1:5000

By default, local development uses SQLite and creates `careerconnect.db` automatically.
To use MySQL, set `DATABASE_URL` in your environment to a SQLAlchemy-compatible MySQL URL.

## First admin account
Register normally, then promote the account in your database:
```sql
UPDATE user SET role = 'admin' WHERE email = 'your-email@example.com';
```
Never expose admin creation as a public registration option.

## GitHub
```bash
git init
git add .
git commit -m "Initial CareerConnect job portal"
git branch -M main
git remote add origin https://github.com/YOUR_USERNAME/CareerConnect.git
git push -u origin main
```

## Render deployment
- Create a new Web Service from the GitHub repository.
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Add environment variables `SECRET_KEY` and `DATABASE_URL`.
- Use a managed MySQL database and its SQLAlchemy connection URL.
- Configure the database provider's required TLS/SSL options.
- Do not commit `.env`, passwords, or resume uploads to GitHub.

## Important production checklist
This is a learning-project starter. Before real public use, add CSRF protection, email verification, rate limiting, secure cookie settings, file-size limits, private resume storage, database migrations, and backups.
