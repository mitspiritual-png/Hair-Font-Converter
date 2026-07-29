import sqlite3
import os
from datetime import datetime, timedelta

DB_PATH = "/Users/mit/.gemini/antigravity/scratch/hari-font-converter/database.db"

def add_subscriber(username, password, hours=2):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    expires_at = (datetime.now() + timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    
    try:
        cursor.execute(
            "INSERT INTO subscribers (username, password, expires_at, is_active) VALUES (?, ?, ?, 1)",
            (username, password, expires_at)
        )
        conn.commit()
        print(f"Successfully added subscriber: {username} (expires at: {expires_at})")
    except sqlite3.IntegrityError:
        # Username already exists, update expiration
        cursor.execute(
            "UPDATE subscribers SET password = ?, expires_at = ?, is_active = 1 WHERE username = ?",
            (password, expires_at, username)
        )
        conn.commit()
        print(f"Subscriber {username} already existed. Updated password and expiration to {expires_at}.")
    finally:
        conn.close()

if __name__ == "__main__":
    add_subscriber("testuser", "password123", 2)
    add_subscriber("expireduser", "expired123", -1) # Already expired subscriber
