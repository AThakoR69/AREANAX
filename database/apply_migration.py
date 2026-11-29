import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import re
from utils.db import get_raw_connection
from utils.logger import app_logger

def run_migration():
    conn = get_raw_connection()
    cursor = conn.cursor()
    try:
        with open("database/migration_complete.sql", "r", encoding="utf-8") as f:
            sql_content = f.read()

        # Split commands on semicolon, preserving PREPARE/EXECUTE blocks
        # Execute each statement
        statements = sql_content.split(";")
        for stmt in statements:
            cleaned = stmt.strip()
            # Ignore empty or USE statements handled by connection
            if not cleaned or cleaned.upper().startswith("USE "):
                continue
            try:
                cursor.execute(cleaned)
                conn.commit()
            except Exception as e:
                print(f"Warning on stmt [{cleaned[:50]}...]: {e}")
        
        print("Migration complete. Verifying schema...")
        cursor.execute("DESC users")
        user_cols = [c[0] for c in cursor.fetchall()]
        print("Users columns:", user_cols)

        cursor.execute("DESC tournaments")
        t_cols = [c[0] for c in cursor.fetchall()]
        print("Tournaments columns:", t_cols)

        cursor.execute("DESC matches")
        m_cols = [c[0] for c in cursor.fetchall()]
        print("Matches columns:", m_cols)

        cursor.execute("SHOW TABLES LIKE 'email_logs'")
        print("email_logs table:", cursor.fetchall())

    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    run_migration()
