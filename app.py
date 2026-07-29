import os
import sqlite3
from datetime import datetime
from flask import Flask, request, jsonify, render_template, redirect, url_for, session
from proxy_manager import proxy_manager

app = Flask(__name__)
app.secret_key = "hari_font_converter_secret_key_1298471"
DB_PATH = os.path.join(os.path.dirname(__file__), "database.db")

# Admin password
ADMIN_USERNAME = "admin"
ADMIN_PASSWORD = "adminpassword123"

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    # Create subscribers table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS subscribers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        expires_at TEXT NOT NULL,  -- ISO format YYYY-MM-DD HH:MM:SS
        is_active INTEGER DEFAULT 1
    )
    """)
    conn.commit()
    conn.close()

# Initialize DB on start
init_db()

# Helper function to check if a subscriber is active
def get_subscriber_status(username):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subscribers WHERE username = ?", (username,))
    row = cursor.fetchone()
    conn.close()
    
    if not row:
        return {"exists": False, "active": False, "reason": "Subscriber not found"}
        
    if row["is_active"] == 0:
        return {"exists": True, "active": False, "reason": "Account is disabled", "row": row}
        
    # Check expiration
    try:
        expires_at = datetime.strptime(row["expires_at"], "%Y-%m-%d %H:%M:%S")
        if expires_at < datetime.now():
            return {"exists": True, "active": False, "reason": f"Subscription expired on {row['expires_at']}", "row": row}
    except Exception as e:
        return {"exists": True, "active": False, "reason": f"Error parsing expiration date: {e}", "row": row}
        
    return {"exists": True, "active": True, "reason": "Active", "row": row}

# Routes
@app.route("/")
def index():
    subscriber_info = None
    if "username" in session:
        status = get_subscriber_status(session["username"])
        if status["active"]:
            subscriber_info = {
                "username": session["username"],
                "expires_at": status["row"]["expires_at"]
            }
        else:
            # Session expired/disabled
            session.pop("username", None)
            
    return render_template("index.html", subscriber_info=subscriber_info)

@app.route("/login", methods=["GET", "POST"])
def login():
    if "username" in session:
        return redirect(url_for("index"))
        
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        
        status = get_subscriber_status(username)
        if not status["exists"]:
            error = "Invalid username or password"
        elif status["row"]["password"] != password:
            error = "Invalid username or password"
        elif not status["active"]:
            error = f"Login disabled: {status['reason']}"
        else:
            session["username"] = username
            return redirect(url_for("index"))
            
    return render_template("login.html", error=error)

@app.route("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("index"))

# Admin Routes
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if "admin_logged_in" in session:
        return redirect(url_for("admin_dashboard"))
        
    error = None
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session["admin_logged_in"] = True
            return redirect(url_for("admin_dashboard"))
        else:
            error = "Invalid admin credentials"
            
    return render_template("login.html", error=error, is_admin=True)

@app.route("/admin")
def admin_dashboard():
    if "admin_logged_in" not in session:
        return redirect(url_for("admin_login"))
        
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM subscribers ORDER BY id DESC")
    subscribers = cursor.fetchall()
    conn.close()
    
    # Process subscribers to check actual active/expired state
    processed_subs = []
    now = datetime.now()
    for sub in subscribers:
        sub_dict = dict(sub)
        is_expired = False
        try:
            expires_at = datetime.strptime(sub_dict["expires_at"], "%Y-%m-%d %H:%M:%S")
            if expires_at < now:
                is_expired = True
        except Exception:
            pass
            
        sub_dict["is_expired"] = is_expired
        processed_subs.append(sub_dict)
        
    # Get active proxies list size for stats
    proxy_count = len(proxy_manager.working_proxies)
    
    return render_template("admin.html", subscribers=processed_subs, proxy_count=proxy_count)

@app.route("/admin/logout")
def admin_logout():
    session.pop("admin_logged_in", None)
    return redirect(url_for("index"))

# Admin APIs
@app.route("/admin/api/subscribers", methods=["POST"])
def admin_add_subscriber():
    if "admin_logged_in" not in session:
        return jsonify({"success": False, "error": "Unauthorized"}), 401
        
    data = request.get_json() or {}
    username = data.get("username", "").strip()
    password = data.get("password", "").strip()
    expires_at = data.get("expires_at", "").strip() # Format: YYYY-MM-DD HH:MM:SS
    
    if not username or not password or not expires_at:
        return jsonify({"success": False, "error": "All fields are required"}), 400
        
    try:
        # Validate expires_at format
        datetime.strptime(expires_at, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return jsonify({"success": False, "error": "Invalid date format. Use YYYY-MM-DD HH:MM:SS"}), 400
        
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO subscribers (username, password, expires_at, is_active) VALUES (?, ?, ?, 1)",
            (username, password, expires_at)
        )
        conn.commit()
    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"success": False, "error": "Username already exists"}), 400
        
    conn.close()
    return jsonify({"success": True})

@app.route("/admin/api/subscribers/<int:sub_id>", methods=["PUT", "DELETE"])
def admin_manage_subscriber(sub_id):
    if "admin_logged_in" not in session:
        return jsonify({"success": False, "error": "Unauthorized"}), 401
        
    conn = get_db()
    cursor = conn.cursor()
    
    if request.method == "DELETE":
        cursor.execute("DELETE FROM subscribers WHERE id = ?", (sub_id,))
        conn.commit()
        conn.close()
        return jsonify({"success": True})
        
    elif request.method == "PUT":
        data = request.get_json() or {}
        is_active = data.get("is_active")
        expires_at = data.get("expires_at")
        password = data.get("password")
        
        updates = []
        params = []
        
        if is_active is not None:
            updates.append("is_active = ?")
            params.append(1 if is_active else 0)
            
        if expires_at is not None:
            expires_at = expires_at.strip()
            try:
                datetime.strptime(expires_at, "%Y-%m-%d %H:%M:%S")
                updates.append("expires_at = ?")
                params.append(expires_at)
            except ValueError:
                conn.close()
                return jsonify({"success": False, "error": "Invalid date format. Use YYYY-MM-DD HH:MM:SS"}), 400
                
        if password is not None and password.strip():
            updates.append("password = ?")
            params.append(password.strip())
            
        if not updates:
            conn.close()
            return jsonify({"success": False, "error": "No updates provided"}), 400
            
        params.append(sub_id)
        query = f"UPDATE subscribers SET {', '.join(updates)} WHERE id = ?"
        cursor.execute(query, params)
        conn.commit()
        conn.close()
        return jsonify({"success": True})

# Conversion Proxy API
@app.route("/api/convert", methods=["POST"])
def convert_api():
    # Authentication check
    if "username" not in session:
        return jsonify({"success": False, "error": "Unauthorized. Please log in."}), 401
        
    status = get_subscriber_status(session["username"])
    if not status["active"]:
        session.pop("username", None)
        return jsonify({"success": False, "error": f"Subscription error: {status['reason']}"}), 403
        
    # Get request fields
    data = request.get_json() or {}
    language = data.get("language", "").strip().lower()
    from_font = data.get("from_font", "").strip()
    to_font = data.get("to_font", "").strip()
    text = data.get("text", "")
    
    if not language or not from_font or not to_font:
        return jsonify({"success": False, "error": "Missing conversion parameters"}), 400
        
    if not text:
        return jsonify({"success": True, "converted_text": ""})
        
    # Process conversion via the proxy manager
    print(f"[Conversion API] Subscriber '{session['username']}' converting {len(text)} chars from {from_font} to {to_font} ({language})")
    try:
        converted = proxy_manager.convert(language, from_font, to_font, text)
        return jsonify({"success": True, "converted_text": converted})
    except Exception as e:
        print(f"[Conversion API] Error converting text: {e}")
        return jsonify({"success": False, "error": f"Internal conversion error: {e}"}), 500

if __name__ == "__main__":
    import os
    port = int(os.environ.get("PORT", 5001))
    app.run(host="0.0.0.0", port=port, debug=True)
