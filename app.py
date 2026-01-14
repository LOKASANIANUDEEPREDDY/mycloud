from flask import Flask, request, send_from_directory, render_template, redirect, session, jsonify, url_for
import os
import json
from datetime import datetime
import logging

# Optional Google Drive imports
try:
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import Flow
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseDownload
    GOOGLE_DRIVE_AVAILABLE = True
except ImportError:
    GOOGLE_DRIVE_AVAILABLE = False
    print("⚠️  Google Drive integration not available. Run: pip install google-auth google-auth-oauthlib google-api-python-client")

app = Flask(__name__)
app.secret_key = "secret123"

# Google OAuth2 Configuration (only if available)
if GOOGLE_DRIVE_AVAILABLE:
    GOOGLE_CLIENT_SECRETS = {
        "web": {
            "client_id": "YOUR_CLIENT_ID.apps.googleusercontent.com",
            "client_secret": "YOUR_CLIENT_SECRET",
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost:5000/google/callback"]
        }
    }

    SCOPES = ['https://www.googleapis.com/auth/drive.readonly',
              'https://www.googleapis.com/auth/drive.file']

# Configure logging - only show our custom messages
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)  # Only show errors, not every request

# Custom logger for actions
action_logger = logging.getLogger('mycloud')
action_logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter('[%(asctime)s] %(message)s', datefmt='%H:%M:%S'))
action_logger.addHandler(handler)

STORAGE = os.path.join(os.path.dirname(__file__), "storage")
REQUESTS_FILE = os.path.join(os.path.dirname(__file__), "download_requests.json")
FILE_LOCKS_FILE = os.path.join(os.path.dirname(__file__), "file_locks.json")
FILE_OWNERSHIP_FILE = os.path.join(os.path.dirname(__file__), "file_ownership.json")
SHARED_FILES_FILE = os.path.join(os.path.dirname(__file__), "shared_files.json")
USERS_FILE = os.path.join(os.path.dirname(__file__), "users.json")
ACTIVITY_LOG_FILE = os.path.join(os.path.dirname(__file__), "activity_log.json")

# Initialize JSON files if they don't exist
if not os.path.exists(REQUESTS_FILE):
    with open(REQUESTS_FILE, 'w') as f:
        json.dump([], f)

if not os.path.exists(FILE_LOCKS_FILE):
    with open(FILE_LOCKS_FILE, 'w') as f:
        json.dump({}, f)

if not os.path.exists(ACTIVITY_LOG_FILE):
    with open(ACTIVITY_LOG_FILE, 'w') as f:
        json.dump([], f)

# Initialize file ownership file if it doesn't exist
if not os.path.exists(FILE_OWNERSHIP_FILE):
    with open(FILE_OWNERSHIP_FILE, 'w') as f:
        json.dump({}, f)

# Initialize shared files file if it doesn't exist
if not os.path.exists(SHARED_FILES_FILE):
    with open(SHARED_FILES_FILE, 'w') as f:
        json.dump({}, f)

def load_requests():
    with open(REQUESTS_FILE, 'r') as f:
        return json.load(f)

def save_requests(requests):
    with open(REQUESTS_FILE, 'w') as f:
        json.dump(requests, f, indent=2)

def load_file_locks():
    with open(FILE_LOCKS_FILE, 'r') as f:
        return json.load(f)

def save_file_locks(locks):
    with open(FILE_LOCKS_FILE, 'w') as f:
        json.dump(locks, f, indent=2)

def load_file_ownership():
    with open(FILE_OWNERSHIP_FILE, 'r') as f:
        return json.load(f)

def save_file_ownership(ownership):
    with open(FILE_OWNERSHIP_FILE, 'w') as f:
        json.dump(ownership, f, indent=2)

def load_shared_files():
    with open(SHARED_FILES_FILE, 'r') as f:
        return json.load(f)

def save_shared_files(shared):
    with open(SHARED_FILES_FILE, 'w') as f:
        json.dump(shared, f, indent=2)

def load_users():
    with open(USERS_FILE, 'r') as f:
        return json.load(f)

def save_users(users):
    with open(USERS_FILE, 'w') as f:
        json.dump(users, f, indent=2)

def log_activity(action_type, username, details):
    """Log user activity"""
    try:
        with open(ACTIVITY_LOG_FILE, 'r') as f:
            activities = json.load(f)
    except:
        activities = []
    
    activities.append({
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'type': action_type,
        'username': username,
        'details': details
    })
    
    # Keep only last 1000 activities
    if len(activities) > 1000:
        activities = activities[-1000:]
    
    with open(ACTIVITY_LOG_FILE, 'w') as f:
        json.dump(activities, f, indent=2)

def get_user_storage_usage(username):
    """Calculate total storage used by a user"""
    total_bytes = 0
    ownership = load_file_ownership()
    
    for filepath, owner in ownership.items():
        if owner == username:
            parts = filepath.split('/')
            if len(parts) == 2:
                date_folder, filename = parts
                file_path = os.path.join(STORAGE, date_folder, filename)
                if os.path.exists(file_path):
                    total_bytes += os.path.getsize(file_path)
    
    return total_bytes / (1024 * 1024)  # Convert to MB

def get_total_storage_usage():
    """Calculate total storage used by all users"""
    total_bytes = 0
    if os.path.exists(STORAGE):
        for date_folder in os.listdir(STORAGE):
            folder_path = os.path.join(STORAGE, date_folder)
            if os.path.isdir(folder_path):
                for filename in os.listdir(folder_path):
                    file_path = os.path.join(folder_path, filename)
                    if os.path.isfile(file_path):
                        total_bytes += os.path.getsize(file_path)
    return total_bytes / (1024 * 1024)  # Convert to MB

def is_media_file(filename):
    """Check if file is an image or video"""
    ext = filename.lower().split('.')[-1]
    return ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'mp4', 'webm', 'mov', 'avi', 'mkv']

def get_google_drive_service():
    """Get Google Drive API service"""
    if not GOOGLE_DRIVE_AVAILABLE:
        return None
    if 'google_credentials' not in session:
        return None
    
    credentials = Credentials(**session['google_credentials'])
    return build('drive', 'v3', credentials=credentials)

def get_google_drive_files():
    """Fetch files from user's Google Drive"""
    if not GOOGLE_DRIVE_AVAILABLE:
        return []
    
    service = get_google_drive_service()
    if not service:
        return []
    
    try:
        results = service.files().list(
            pageSize=100,
            fields="files(id, name, mimeType, modifiedTime, size, webViewLink)",
            orderBy="modifiedTime desc"
        ).execute()
        
        files = results.get('files', [])
        drive_files = []
        
        for file in files:
            # Skip folders
            if file['mimeType'] == 'application/vnd.google-apps.folder':
                continue
                
            drive_files.append({
                'id': file['id'],
                'name': file['name'],
                'date': file['modifiedTime'][:10],
                'size': file.get('size', 'N/A'),
                'source': 'drive',
                'path': f"drive/{file['id']}"
            })
        
        return drive_files
    except Exception as e:
        action_logger.error(f"Error fetching Google Drive files: {e}")
        return []

def get_all_files(owner_filter=None):
    """Get all files organized by date folders, optionally filtered by owner"""
    files_by_date = []
    if not os.path.exists(STORAGE):
        return files_by_date
    
    ownership = load_file_ownership()
    
    for date_folder in sorted(os.listdir(STORAGE), reverse=True):
        folder_path = os.path.join(STORAGE, date_folder)
        if os.path.isdir(folder_path):
            for filename in os.listdir(folder_path):
                file_path = os.path.join(folder_path, filename)
                if os.path.isfile(file_path):
                    filepath = f"{date_folder}/{filename}"
                    # Filter by owner if specified
                    if owner_filter and ownership.get(filepath) != owner_filter:
                        continue
                    files_by_date.append({
                        'date': date_folder,
                        'name': filename,
                        'path': filepath
                    })
    return files_by_date

def get_user_folder(username):
    """Get the storage folder path for a specific user (uses date-based structure)"""
    # Since files are organized by date, not user, return the main storage folder
    return STORAGE

@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = request.form.get("username")
        p = request.form.get("password")
        users = load_users()
        if u in users and users[u]["password"] == p:
            session["user"] = u
            session["role"] = users[u]["role"]
            action_logger.info(f"✓ LOGIN: {u} ({users[u]['role']})")
            log_activity('login', u, 'User logged in')
            return redirect("/choice")
    return render_template("login.html", google_available=GOOGLE_DRIVE_AVAILABLE)

@app.route("/google/authorize")
def google_authorize():
    """Initiate Google OAuth flow"""
    if not GOOGLE_DRIVE_AVAILABLE:
        return "Google Drive integration not available. Please install required packages.", 503
    
    # Save client secrets to temp file
    secrets_file = os.path.join(os.path.dirname(__file__), 'client_secrets.json')
    with open(secrets_file, 'w') as f:
        json.dump(GOOGLE_CLIENT_SECRETS, f)
    
    flow = Flow.from_client_secrets_file(
        secrets_file,
        scopes=SCOPES,
        redirect_uri=url_for('google_callback', _external=True)
    )
    
    authorization_url, state = flow.authorization_url(
        access_type='offline',
        include_granted_scopes='true'
    )
    
    session['oauth_state'] = state
    return redirect(authorization_url)

@app.route("/google/callback")
def google_callback():
    """Handle Google OAuth callback"""
    state = session.get('oauth_state')
    
    secrets_file = os.path.join(os.path.dirname(__file__), 'client_secrets.json')
    flow = Flow.from_client_secrets_file(
        secrets_file,
        scopes=SCOPES,
        state=state,
        redirect_uri=url_for('google_callback', _external=True)
    )
    
    flow.fetch_token(authorization_response=request.url)
    
    credentials = flow.credentials
    session['google_credentials'] = {
        'token': credentials.token,
        'refresh_token': credentials.refresh_token,
        'token_uri': credentials.token_uri,
        'client_id': credentials.client_id,
        'client_secret': credentials.client_secret,
        'scopes': credentials.scopes
    }
    
    # Get user info
    session['google_connected'] = True
    action_logger.info(f"✓ GOOGLE DRIVE: Connected for user {session.get('user', 'guest')}")
    
    return redirect("/choice")

@app.route("/google/disconnect")
def google_disconnect():
    """Disconnect Google Drive"""
    if 'google_credentials' in session:
        del session['google_credentials']
    if 'google_connected' in session:
        del session['google_connected']
    action_logger.info(f"GOOGLE DRIVE: Disconnected for user {session.get('user', 'guest')}")
    return redirect("/choice")

@app.route("/choice")
def choice():
    if "user" not in session:
        return redirect("/")
    requests_list = load_requests()
    pending_count = len([r for r in requests_list if r['status'] == 'pending'])
    google_connected = session.get('google_connected', False)
    return render_template("choice.html", role=session.get("role"), pending_count=pending_count, 
                         google_connected=google_connected, google_available=GOOGLE_DRIVE_AVAILABLE)

@app.route("/upload-page")
def upload_page():
    if "user" not in session:
        return redirect("/")
    requests_list = load_requests()
    pending_count = len([r for r in requests_list if r['status'] == 'pending'])
    return render_template("upload.html", role=session.get("role"), pending_count=pending_count)

@app.route("/download-page")
def download_page():
    if "user" not in session:
        return redirect("/")
    
    locks = load_file_locks()
    
    # Get local files
    if session.get("role") == "private":
        local_files = get_all_files(owner_filter=session['user'])
    elif session.get("role") == "admin":
        local_files = get_all_files()
    else:
        local_files = get_all_files()
    
    # Add Google Drive files if connected
    drive_files = []
    if session.get('google_connected'):
        drive_files = get_google_drive_files()
    
    # Combine local and drive files
    all_files = local_files + drive_files
    
    # Prepare render based on role
    users = load_users()
    if session.get("role") == "private":
        return render_template("download.html", files=all_files, role=session.get("role"), 
                             approved_files=[], locks=locks, google_connected=session.get('google_connected', False), users=users)
    elif session.get("role") == "admin":
        return render_template("download.html", files=all_files, role=session.get("role"), 
                             approved_files=[], locks=locks, google_connected=session.get('google_connected', False), users=users)
    else:
        # Regular users can see all files and request downloads
        requests_list = load_requests()
        approved_files = [r['filename'] for r in requests_list if r['user'] == session['user'] and r['status'] == 'approved']
        return render_template("download.html", files=all_files, role=session.get("role"), 
                             approved_files=approved_files, locks=locks, google_connected=session.get('google_connected', False), users=USERS)

@app.route("/upload", methods=["POST"])
def upload():
    if "user" not in session:
        return redirect("/")
    
    files = request.files.getlist("file")
    file_password = request.form.get("file_password", "").strip()
    
    # Check storage limit for non-admin users
    users = load_users()
    if session.get("role") != "admin":
        current_usage = get_user_storage_usage(session["user"])
        storage_limit = users[session["user"]].get("storage_limit_mb", -1)
        
        if storage_limit > 0:
            # Calculate total size of files being uploaded
            upload_size = sum(len(f.read()) for f in files) / (1024 * 1024)
            # Reset file pointers
            for f in files:
                f.seek(0)
            
            if current_usage + upload_size > storage_limit:
                return f"Storage limit exceeded. You have {storage_limit}MB limit, currently using {current_usage:.2f}MB. This upload would add {upload_size:.2f}MB.", 403
    
    # Create date folder
    today = datetime.now().strftime("%Y-%m-%d")
    date_folder = os.path.join(STORAGE, today)
    if not os.path.exists(date_folder):
        os.makedirs(date_folder)
    
    uploaded_count = 0
    ownership = load_file_ownership()
    locks = load_file_locks() if file_password and session.get("role") == "private" else None
    
    for f in files:
        if f.filename:
            # Save file in date folder
            filepath = f"{today}/{f.filename}"
            f.save(os.path.join(date_folder, f.filename))
            
            # Track file ownership
            ownership[filepath] = session["user"]
            
            # Save password lock if provided (for user3 and user4)
            if locks is not None:
                locks[filepath] = {
                    "password": file_password,
                    "owner": session["user"]
                }
            
            uploaded_count += 1
    
    # Save ownership and locks after all uploads
    save_file_ownership(ownership)
    if locks is not None:
        save_file_locks(locks)
        action_logger.info(f"🔒 UPLOAD: {session['user']} uploaded {uploaded_count} file(s) with lock to {today}/")
        log_activity('upload', session['user'], f"Uploaded {uploaded_count} password-protected file(s)")
    else:
        action_logger.info(f"📤 UPLOAD: {session['user']} uploaded {uploaded_count} file(s) to {today}/")
        log_activity('upload', session['user'], f"Uploaded {uploaded_count} file(s)")
    
    return redirect("/upload-page")

@app.route("/download/<path:filepath>")
def download(filepath):
    if "user" not in session:
        return redirect("/")
    
    # Check if file has lock
    locks = load_file_locks()
    if filepath in locks:
        # Check if password was verified in session
        verified_key = f"verified_{filepath}"
        if verified_key not in session:
            return redirect(f"/lock/{filepath}")
    
    # Split filepath into date and filename
    parts = filepath.split('/')
    if len(parts) == 2:
        date_folder, filename = parts
        directory = os.path.join(STORAGE, date_folder)
    else:
        # Fallback for old files without date folder
        filename = filepath
        directory = STORAGE
    
    ownership = load_file_ownership()
    
    # Admin can download any file
    if session.get("role") == "admin":
        action_logger.info(f"📥 DOWNLOAD: admin downloaded '{filename}'")
        log_activity('download', session['user'], f"Downloaded {filename}")
        return send_from_directory(directory, filename, as_attachment=True)
    
    # Private users can download their own files without approval
    if session.get("role") == "private" and ownership.get(filepath) == session['user']:
        action_logger.info(f"📥 DOWNLOAD: {session['user']} downloaded their file '{filename}'")
        log_activity('download', session['user'], f"Downloaded {filename}")
        return send_from_directory(directory, filename, as_attachment=True)
    
    # Check if file is shared with the user
    shared_files = load_shared_files()
    user_shared_files = shared_files.get(session['user'], [])
    
    if filepath in user_shared_files:
        action_logger.info(f"📥 DOWNLOAD: {session['user']} downloaded shared file '{filename}'")
        log_activity('download', session['user'], f"Downloaded shared file {filename}")
        return send_from_directory(directory, filename, as_attachment=True)
    
    # Regular users can download only if they have approved request
    requests_list = load_requests()
    approved = any(r['filename'] == filepath and r['user'] == session['user'] and r['status'] == 'approved' for r in requests_list)
    
    if approved:
        action_logger.info(f"📥 DOWNLOAD: {session['user']} downloaded '{filename}'")
        log_activity('download', session['user'], f"Downloaded {filename}")
        return send_from_directory(directory, filename, as_attachment=True)
    else:
        return "Access denied. Please request download permission from admin.", 403

@app.route("/delete/<path:filepath>", methods=["POST"])
def delete(filepath):
    if "user" not in session:
        return redirect("/")
    if session.get("role") != "admin":
        return "Access denied. Only admin can delete files.", 403
    
    # Split filepath into date and filename
    parts = filepath.split('/')
    if len(parts) == 2:
        date_folder, filename = parts
        file_path = os.path.join(STORAGE, date_folder, filename)
    else:
        file_path = os.path.join(STORAGE, filepath)
    
    if os.path.exists(file_path):
        os.remove(file_path)
        
        # Remove from locks if it exists
        locks = load_file_locks()
        if filepath in locks:
            del locks[filepath]
            save_file_locks(locks)
        
        # Remove from ownership
        ownership = load_file_ownership()
        if filepath in ownership:
            del ownership[filepath]
            save_file_ownership(ownership)
        
        action_logger.info(f"🗑️ DELETE: admin deleted '{filepath}'")
    return redirect("/download-page")

@app.route("/lock/<path:filepath>", methods=["GET", "POST"])
def lock_verify(filepath):
    if "user" not in session:
        return redirect("/")
    
    locks = load_file_locks()
    if filepath not in locks:
        return redirect(f"/download/{filepath}")
    
    error = None
    if request.method == "POST":
        entered_password = request.form.get("password")
        if entered_password == locks[filepath]["password"]:
            session[f"verified_{filepath}"] = True
            action_logger.info(f"🔓 UNLOCK: {session['user']} unlocked '{filepath}'")
            
            # Check if preview was requested
            if request.form.get("action") == "preview":
                return redirect(f"/preview/{filepath}")
            else:
                return redirect(f"/download/{filepath}")
        else:
            error = "Incorrect password"
    
    parts = filepath.split('/')
    filename = parts[-1] if len(parts) > 1 else filepath
    is_media = is_media_file(filename)
    
    return render_template("lock.html", filepath=filepath, filename=filename, error=error, is_media=is_media)

@app.route("/preview/<path:filepath>")
def preview(filepath):
    if "user" not in session:
        return redirect("/")
    
    # Check if file has lock and if it's verified
    locks = load_file_locks()
    if filepath in locks:
        verified_key = f"verified_{filepath}"
        if verified_key not in session:
            return redirect(f"/lock/{filepath}")
    
    # Split filepath into date and filename
    parts = filepath.split('/')
    if len(parts) == 2:
        date_folder, filename = parts
    else:
        filename = filepath
    
    # Check if it's a media file
    if not is_media_file(filename):
        return "This file cannot be previewed", 400
    
    action_logger.info(f"👁️ PREVIEW: {session['user']} previewed '{filename}'")
    return render_template("preview.html", filepath=filepath, filename=filename)

@app.route("/serve/<path:filepath>")
def serve_file(filepath):
    """Serve file for preview"""
    if "user" not in session:
        return "Unauthorized", 401
    
    # Check if file has lock and if it's verified
    locks = load_file_locks()
    if filepath in locks:
        verified_key = f"verified_{filepath}"
        if verified_key not in session:
            return "Unauthorized", 401
    
    parts = filepath.split('/')
    if len(parts) == 2:
        date_folder, filename = parts
        directory = os.path.join(STORAGE, date_folder)
    else:
        filename = filepath
        directory = STORAGE
    
    return send_from_directory(directory, filename)

@app.route("/request-download", methods=["POST"])
def request_download():
    if "user" not in session:
        return redirect("/")
    
    filename = request.form.get("filename")
    requests_list = load_requests()
    
    # Check if request already exists for this user and file
    existing = [r for r in requests_list if r['filename'] == filename and r['user'] == session['user'] and r['status'] == 'pending']
    if existing:
        return jsonify({"success": False, "message": "Request already pending"})
    
    new_request = {
        "id": len(requests_list) + 1,
        "user": session['user'],
        "filename": filename,
        "status": "pending",
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    requests_list.append(new_request)
    save_requests(requests_list)
    action_logger.info(f"🔔 REQUEST: {session['user']} requested download for '{filename}'")
    
    return jsonify({"success": True, "message": "Download request sent to admin"})

@app.route("/requests")
def view_requests():
    if "user" not in session:
        return redirect("/")
    if session.get("role") != "admin":
        return "Access denied. Only admin can view requests.", 403
    
    requests_list = load_requests()
    return render_template("requests.html", requests=requests_list)

@app.route("/handle-request/<int:request_id>/<action>", methods=["POST"])
def handle_request(request_id, action):
    if "user" not in session:
        return redirect("/")
    if session.get("role") != "admin":
        return "Access denied.", 403
    
    requests_list = load_requests()
    for req in requests_list:
        if req['id'] == request_id:
            req['status'] = 'approved' if action == 'accept' else 'declined'
            if action == 'accept':
                action_logger.info(f"✅ APPROVED: admin approved {req['user']}'s request for '{req['filename']}'")
            else:
                action_logger.info(f"❌ DECLINED: admin declined {req['user']}'s request for '{req['filename']}'")
            break
    
    save_requests(requests_list)
    return redirect("/requests")

@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/")
    
    username = session['user']
    
    # Get all files for the user
    files = get_all_files(owner_filter=username)
    
    # Calculate storage stats
    total_files = len(files)
    total_size = 0
    file_types = {}
    
    for file_info in files:
        # Get actual file path and size
        filepath = os.path.join(STORAGE, file_info['path'])
        if os.path.isfile(filepath):
            size = os.path.getsize(filepath)
            total_size += size
            ext = os.path.splitext(file_info['name'])[1].lower()
            file_types[ext] = file_types.get(ext, 0) + 1
    
    # Format size
    size_mb = total_size / (1024 * 1024)
    
    return render_template("dashboard_stats.html", 
                         username=username,
                         total_files=total_files,
                         total_size=f"{size_mb:.2f} MB",
                         file_types=file_types)

@app.route("/recent")
def recent_files():
    if "user" not in session:
        return redirect("/")
    
    username = session['user']
    
    # Get all files for the user
    all_files = get_all_files(owner_filter=username)
    files = []
    
    for file_info in all_files:
        filepath = os.path.join(STORAGE, file_info['path'])
        if os.path.isfile(filepath):
            files.append({
                'name': file_info['name'],
                'modified': datetime.fromtimestamp(os.path.getmtime(filepath)).strftime('%Y-%m-%d %H:%M:%S'),
                'size': os.path.getsize(filepath)
            })
    
    # Sort by modification time
    files.sort(key=lambda x: x['modified'], reverse=True)
    files = files[:20]  # Show only 20 most recent
    
    return render_template("recent.html", files=files, username=username)

@app.route("/shared")
def shared_files():
    if "user" not in session:
        return redirect("/")
    
    username = session['user']
    shared = load_shared_files()
    
    # Get files shared with this user
    user_shared_files = shared.get(username, [])
    files = []
    
    for filepath in user_shared_files:
        full_path = os.path.join(STORAGE, filepath)
        if os.path.isfile(full_path):
            files.append({
                'name': os.path.basename(filepath),
                'path': filepath,
                'date': filepath.split('/')[0] if '/' in filepath else 'Unknown',
                'size': os.path.getsize(full_path)
            })
    
    return render_template("shared.html", files=files, username=username)

@app.route("/share-file", methods=["POST"])
def share_file():
    if "user" not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    filepath = request.form.get('filepath')
    share_with = request.form.get('share_with')
    
    if not filepath or not share_with:
        return jsonify({'success': False, 'message': 'Missing parameters'}), 400
    
    # Check if user exists
    if share_with not in USERS:
        return jsonify({'success': False, 'message': 'User not found'}), 404
    
    shared = load_shared_files()
    
    # Initialize user's shared files list if not exists
    if share_with not in shared:
        shared[share_with] = []
    
    # Add file to shared list if not already shared
    if filepath not in shared[share_with]:
        shared[share_with].append(filepath)
        save_shared_files(shared)
        action_logger.info(f"📤 SHARE: {session['user']} shared {filepath} with {share_with}")
        return jsonify({'success': True, 'message': f'File shared with {share_with}'})
    else:
        return jsonify({'success': False, 'message': 'File already shared with this user'})

@app.route("/unshare-file", methods=["POST"])
def unshare_file():
    if "user" not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    filepath = request.form.get('filepath')
    unshare_from = request.form.get('unshare_from')
    
    if not filepath or not unshare_from:
        return jsonify({'success': False, 'message': 'Missing parameters'}), 400
    
    shared = load_shared_files()
    
    if unshare_from in shared and filepath in shared[unshare_from]:
        shared[unshare_from].remove(filepath)
        save_shared_files(shared)
        action_logger.info(f"🚫 UNSHARE: {session['user']} unshared {filepath} from {unshare_from}")
        return jsonify({'success': True, 'message': f'File unshared from {unshare_from}'})
    else:
        return jsonify({'success': False, 'message': 'File not shared with this user'})

@app.route("/favorites")
def favorites_page():
    if "user" not in session:
        return redirect("/")
    
    # Placeholder for future favorites functionality
    return render_template("favorites.html", files=[], username=session['user'])

@app.route("/trash")
def trash_page():
    if "user" not in session:
        return redirect("/")
    
    # Placeholder for future trash functionality
    return render_template("trash.html", files=[], username=session['user'])

@app.route("/settings")
def settings_page():
    if "user" not in session:
        return redirect("/")
    
    users = load_users()
    user = session['user']
    user_info = users.get(user, {})
    
    return render_template("settings.html", 
                         username=user,
                         role=user_info.get('role', 'user'))

@app.route("/admin")
def admin_panel():
    if "user" not in session or session.get('role') != 'admin':
        return "Access denied. Admin only.", 403
    
    users = load_users()
    total_storage = get_total_storage_usage()
    
    # Get storage usage per user
    user_storage = {}
    for username in users:
        user_storage[username] = get_user_storage_usage(username)
    
    # Get activity log
    try:
        with open(ACTIVITY_LOG_FILE, 'r') as f:
            activities = json.load(f)
            activities = activities[-50:]  # Last 50 activities
            activities.reverse()  # Most recent first
    except:
        activities = []
    
    return render_template("admin_panel.html", 
                         users=users,
                         user_storage=user_storage,
                         total_storage=total_storage,
                         activities=activities,
                         username=session['user'])

@app.route("/admin/create-user", methods=["POST"])
def create_user():
    if "user" not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    username = request.form.get('username')
    password = request.form.get('password')
    role = request.form.get('role', 'user')
    storage_limit = int(request.form.get('storage_limit', 1024))
    
    if not username or not password:
        return jsonify({'success': False, 'message': 'Username and password required'})
    
    users = load_users()
    
    if username in users:
        return jsonify({'success': False, 'message': 'User already exists'})
    
    users[username] = {
        'password': password,
        'role': role,
        'storage_limit_mb': storage_limit
    }
    
    save_users(users)
    log_activity('create_user', session['user'], f"Created user: {username} (role: {role})")
    action_logger.info(f"👤 CREATE USER: {session['user']} created user '{username}' with role '{role}'")
    
    return jsonify({'success': True, 'message': f'User {username} created successfully'})

@app.route("/admin/delete-user", methods=["POST"])
def delete_user():
    if "user" not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    username = request.form.get('username')
    
    if not username:
        return jsonify({'success': False, 'message': 'Username required'})
    
    if username == session['user']:
        return jsonify({'success': False, 'message': 'Cannot delete yourself'})
    
    users = load_users()
    
    if username not in users:
        return jsonify({'success': False, 'message': 'User not found'})
    
    del users[username]
    save_users(users)
    log_activity('delete_user', session['user'], f"Deleted user: {username}")
    action_logger.info(f"🗑️ DELETE USER: {session['user']} deleted user '{username}'")
    
    return jsonify({'success': True, 'message': f'User {username} deleted successfully'})

@app.route("/admin/update-storage-limit", methods=["POST"])
def update_storage_limit():
    if "user" not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    username = request.form.get('username')
    storage_limit = request.form.get('storage_limit')
    
    if not username or storage_limit is None:
        return jsonify({'success': False, 'message': 'Username and storage limit required'})
    
    try:
        storage_limit = int(storage_limit)
    except:
        return jsonify({'success': False, 'message': 'Invalid storage limit'})
    
    users = load_users()
    
    if username not in users:
        return jsonify({'success': False, 'message': 'User not found'})
    
    users[username]['storage_limit_mb'] = storage_limit
    save_users(users)
    log_activity('update_storage', session['user'], f"Updated storage limit for {username}: {storage_limit}MB")
    action_logger.info(f"💾 UPDATE STORAGE: {session['user']} set {username}'s limit to {storage_limit}MB")
    
    return jsonify({'success': True, 'message': f'Storage limit updated to {storage_limit}MB'})

@app.route("/logout")
def logout():
    user = session.get('user')
    if user:
        action_logger.info(f"👋 LOGOUT: {user}")
    session.pop("user", None)
    return redirect("/")

if __name__ == "__main__":
    port = int(os.environ.get('PORT', 5000))
    debug = os.environ.get('DEBUG', 'True') == 'True'
    app.run(host='0.0.0.0', port=port, debug=debug)
