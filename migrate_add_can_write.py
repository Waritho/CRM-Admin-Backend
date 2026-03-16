"""
migrate_add_can_write.py
========================
One-time migration to add `can_write` column to the `client_users` table.
Safe to run multiple times — uses IF NOT EXISTS.
"""
from app.database import engine
from sqlalchemy import text

def run():
    with engine.connect() as conn:
        conn.execute(text(
            "ALTER TABLE client_users ADD COLUMN IF NOT EXISTS can_write BOOLEAN NOT NULL DEFAULT TRUE;"
        ))
        conn.commit()
    print("Migration OK: can_write column added to client_users (existing rows default to TRUE = read+write)")

if __name__ == "__main__":
    run()
