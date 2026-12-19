# TeleMed (backend + AI assistant)

## Run
    pip install -r requirements.txt
    python app.py
Open http://localhost:5000 (do not open the HTML files directly).

## Demo accounts (password: Demo@123)
- Patient: ali@example.com
- Doctor: ahmed@telemed.my (also fatima@, hassan@, ayesha@, usman@, zainab@)

## AI assistant
Without a key it gives basic built-in help. For full AI replies, set a Claude API key
(from https://console.anthropic.com, usage is billed) before starting:

    Windows PowerShell:  $env:ANTHROPIC_API_KEY="your-key"
    Mac/Linux:           export ANTHROPIC_API_KEY="your-key"

## Not production ready
Video calls are a placeholder. Doctor licences are not verified, demo passwords are public,
and there is no rate limiting or HTTPS. Fix these before using real patient data.

## Database (folder `database/`)
- `telemed.db`: SQLite database the app uses (demo accounts included). Recreated automatically if deleted.
  View it with "DB Browser for SQLite".
- `telemed_mysql.sql`: the same design for MySQL/MariaDB with foreign keys. Import it in phpMyAdmin.
  It is for your submission or a later migration; the app does not connect to MySQL.

Tables: users (patients and doctors), appointments, slots, prescriptions, messages.

## Tests
    pip install pytest
    python -m pytest -v
