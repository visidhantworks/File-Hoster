from flask import Flask, render_template, request, redirect, url_for, session, send_from_directory, jsonify
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
import os, json, re, secrets

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret")

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
USER_UPLOADS_ROOT = os.path.join(BASE_DIR, "uploads")
USERS_FILE = os.path.join(BASE_DIR, "users.json")
UPLOADS_META_FILE = os.path.join(BASE_DIR, "uploads.json")

os.makedirs(USER_UPLOADS_ROOT, exist_ok=True)

def load_json(path, default):
    if not os.path.exists(path):
        with open(path, "w") as f:
            json.dump(default, f)
        return default
    with open(path, "r") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError:
            return default

def save_json(path, data):
    with open(path, "w") as f:
        json.dump(data, f, indent=2)

def get_users():
    return load_json(USERS_FILE, {"users": []})

def get_uploads():
    return load_json(UPLOADS_META_FILE, {"files": []})

def set_users(data):
    save_json(USERS_FILE, data)

def set_uploads(data):
    save_json(UPLOADS_META_FILE, data)

def init_defaults():
    users = get_users()
    if not users["users"]:
        users["users"].append({
            "username": "admin", 
            "password": generate_password_hash("admin")
        })
        set_users(users)

def validate_username(username):
    return 3 <= len(username) <= 20 and re.match("^[a-zA-Z0-9_]+$", username)

def validate_password(password):
    return len(password) >= 6

def get_user_upload_folder(username):
    folder = os.path.join(USER_UPLOADS_ROOT, username)
    os.makedirs(folder, exist_ok=True)
    return folder

@app.route("/")
def home():
    if "user" not in session:
        return redirect(url_for("login"))
    user = session["user"]
    uploads = get_uploads()["files"]
    user_files = [f for f in uploads if f["uploader"] == user]
    return render_template("index.html", user=user, files=user_files)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        users = get_users()["users"]
        for u in users:
            if u["username"] == username and check_password_hash(u["password"], password):
                session["user"] = username
                return redirect(url_for("home"))
        return render_template("login.html", error="Invalid username or password")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        
        if not validate_username(username):
            return render_template("register.html", error="Username must be 3-20 chars (letters, numbers, _)")
        if not validate_password(password):
            return render_template("register.html", error="Password must be 6+ characters")
        
        users = get_users()
        if any(u["username"] == username for u in users["users"]):
            return render_template("register.html", error="Username already exists")
        
        users["users"].append({
            "username": username,
            "password": generate_password_hash(password)
        })
        set_users(users)
        # Create user upload folder
        get_user_upload_folder(username)
        return redirect(url_for("login"))
    
    return render_template("register.html")

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect(url_for("login"))

@app.route("/upload", methods=["POST"])
def upload():
    if "user" not in session:
        return redirect(url_for("login"))
    user = session["user"]

    if "file" not in request.files:
        return redirect(url_for("home"))
    file = request.files["file"]
    if file.filename == "":
        return redirect(url_for("home"))

    filename = secure_filename(file.filename)
    user_folder = get_user_upload_folder(user)
    filepath = os.path.join(user_folder, filename)
    file.save(filepath)

    uploads = get_uploads()
    # unique random token for sharing
    share_token = secrets.token_urlsafe(8)

    uploads["files"].append({
        "filename": filename,
        "uploader": user,
        "share_token": share_token
    })
    set_uploads(uploads)

    return redirect(url_for("home"))

@app.route("/files/<username>/<filename>")
def serve_file(username, filename):
    user_folder = get_user_upload_folder(username)
    return send_from_directory(user_folder, filename, as_attachment=False)

@app.route("/s/<token>")
def shared_file(token):
    uploads = get_uploads()["files"]
    match = next((f for f in uploads if f["share_token"] == token), None)
    if not match:
        return "File not found or link expired", 404
    path = os.path.join(get_user_upload_folder(match["uploader"]), match["filename"])
    if not os.path.exists(path):
        return "File not found", 404
    return send_from_directory(get_user_upload_folder(match["uploader"]), match["filename"], as_attachment=False)

@app.route("/api/files")
def api_files():
    if "user" not in session:
        return jsonify({"error": "unauthorized"}), 401
    return jsonify(get_uploads())

if __name__ == "__main__":
    init_defaults()
    port = int(os.environ.get("PORT", 4545))
    app.run(host="0.0.0.0", port=port)
