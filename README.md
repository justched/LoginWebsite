# Login Website (Flask) - Docker Compose
## Features
- Registration & Login (Flask + Flask-Login)
- Password reset via email (uses MailHog for dev email capture)
- PostgreSQL database
- Dockerized with Docker Compose (web, db, mailhog)

## Quick start
1. Copy `.env.example` to `.env` and change secrets if you want.
2. Run: `docker compose up --build`
3. Open the app at http://localhost:5000
4. Open MailHog web UI at http://localhost:8025 to see password reset emails.

## Notes
- This setup is for development / homework use. Change SECRET_KEY and DB passwords for production.
