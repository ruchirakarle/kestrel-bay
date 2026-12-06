# check_db.py: a quick test that we can connect to the Neon database.
# It reads DATABASE_URL from the .env file, connects, and prints the
# PostgreSQL version. It never prints the URL or the password.
# Run it with:  .\.venv\Scripts\python.exe check_db.py

import os

import psycopg
from dotenv import load_dotenv

load_dotenv()
database_url = os.getenv("DATABASE_URL")

if not database_url:
    print("Problem: DATABASE_URL is missing. Check that .env exists and has a DATABASE_URL line.")
else:
    try:
        with psycopg.connect(database_url, connect_timeout=15) as conn:
            version = conn.execute("SELECT version()").fetchone()[0]
        print("Connected OK")
        print(version)
    except psycopg.OperationalError as error:
        print("Problem: could not connect to the database.")
        print("Tip: on Neon, the URL should end with ?sslmode=require")
        print("Details:", str(error).replace(database_url, "<DATABASE_URL>"))
