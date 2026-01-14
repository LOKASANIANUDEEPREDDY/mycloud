from flask import Flask, request, send_from_directory, render_template, redirect, session, jsonify, url_for, abort, send_file
import os
import json
import re
from datetime import datetime
import logging
from functools import wraps
from werkzeug.utils import secure_filename
from io import BytesIO
import zipfile
import mimetypes
import hashlib
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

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
app.secret_key = os.environ.get('SECRET_KEY', "secret123")
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max file size

# Configure comprehensive logging
logging.basicConfig(
    filename=os.path.join(os.path.dirname(__file__), 'app.log'),
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s in %(module)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# Console logger for actions
action_logger = logging.getLogger('mycloud.actions')
action_logger.setLevel(logging.INFO)
console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter('[%(asctime)s] %(message)s', datefmt='%H:%M:%S'))
action_logger.addHandler(console_handler)

# Error logger
error_logger = logging.getLogger('mycloud.errors')
error_logger.setLevel(logging.ERROR)

# Suppress Flask's default logging
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)

# ====================
# SECURITY & VALIDATION HELPERS
# ====================

def sanitize_filename(filename):
    """Sanitize filename to prevent path traversal and injection attacks"""
    try:
        # Use werkzeug's secure_filename
        filename = secure_filename(filename)
        # Additional sanitization
        filename = re.sub(r'[^\w\s\-\.]', '_', filename)
        # Limit length
        if len(filename) > 255:
            name, ext = os.path.splitext(filename)
            filename = name[:250] + ext
        return filename if filename else 'unnamed_file'
    except Exception as e:
        error_logger.error(f"Filename sanitization error: {e}")
        return 'unnamed_file'

def validate_path(filepath):
    """Validate file path to prevent directory traversal"""
    try:
        # Remove any attempts at path traversal
        filepath = filepath.replace('..', '').replace('//', '/')
        # Ensure it doesn't start with /
        filepath = filepath.lstrip('/')
        return filepath
    except:
        return ''

def login_required(f):
    """Decorator to require login"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session:
            return redirect('/')
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    """Decorator to require admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user' not in session or session.get('role') != 'admin':
            error_logger.warning(f"Unauthorized admin access attempt by {session.get('user', 'unknown')}")
            return render_template('error.html', error='Admin access required', code=403), 403
        return f(*args, **kwargs)
    return decorated_function

# ====================
# SAFE JSON OPERATIONS
# ====================

def safe_load_json(filepath, default=None):
    """Safely load JSON file with error handling"""
    try:
        if not os.path.exists(filepath):
            default_value = default if default is not None else ({} if 'file' in filepath.lower() else [])
            return default_value
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        error_logger.error(f"JSON decode error in {filepath}: {e}")
        return default if default is not None else ({} if 'file' in filepath.lower() else [])
    except Exception as e:
        error_logger.error(f"Error loading {filepath}: {e}")
        return default if default is not None else ({} if 'file' in filepath.lower() else [])

def safe_save_json(filepath, data):
    """Safely save JSON file with backup"""
    try:
        # Create backup if file exists
        if os.path.exists(filepath):
            backup_path = f"{filepath}.backup"
            try:
                with open(filepath, 'r') as src:
                    with open(backup_path, 'w', encoding='utf-8') as dst:
                        dst.write(src.read())
            except:
                pass
        
        # Write new data
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        # Remove backup on success
        backup_path = f"{filepath}.backup"
        if os.path.exists(backup_path):
            try:
                os.remove(backup_path)
            except:
                pass
        
        return True
    except Exception as e:
        error_logger.error(f"Error saving {filepath}: {e}")
        # Restore from backup if available
        backup_path = f"{filepath}.backup"
        if os.path.exists(backup_path):
            try:
                os.rename(backup_path, filepath)
                error_logger.info(f"Restored {filepath} from backup")
            except:
                pass
        return False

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
THUMBNAILS_DIR = os.path.join(os.path.dirname(__file__), "thumbnails")
REQUESTS_FILE = os.path.join(os.path.dirname(__file__), "download_requests.json")
FILE_LOCKS_FILE = os.path.join(os.path.dirname(__file__), "file_locks.json")
FILE_OWNERSHIP_FILE = os.path.join(os.path.dirname(__file__), "file_ownership.json")
SHARED_FILES_FILE = os.path.join(os.path.dirname(__file__), "shared_files.json")
USERS_FILE = os.path.join(os.path.dirname(__file__), "users.json")
ACTIVITY_LOG_FILE = os.path.join(os.path.dirname(__file__), "activity_log.json")
FOLDERS_FILE = os.path.join(os.path.dirname(__file__), "folders.json")
BANDWIDTH_FILE = os.path.join(os.path.dirname(__file__), "bandwidth.json")

# Email configuration
EMAIL_CONFIG = {
    'enabled': True,  # Set to True to enable email notifications
    'smtp_server': 'smtp.gmail.com',
    'smtp_port': 587,
    'sender_email': os.environ.get('MYCLOUD_EMAIL_SENDER', 'your-email@gmail.com'),
    'sender_password': os.environ.get('MYCLOUD_EMAIL_PASSWORD', 'your-app-password'),
    'admin_email': os.environ.get('MYCLOUD_ADMIN_EMAIL', 'admin@example.com')
}

# WhatsApp configuration (using Twilio)
WHATSAPP_CONFIG = {
    'enabled': True,  # Set to True to enable WhatsApp notifications
    'account_sid': os.environ.get('TWILIO_ACCOUNT_SID', 'your-twilio-account-sid'),
    'auth_token': os.environ.get('TWILIO_AUTH_TOKEN', 'your-twilio-auth-token'),
    'from_number': 'whatsapp:+14155238886',  # Twilio WhatsApp number
    'admin_number': os.environ.get('WHATSAPP_ADMIN_NUMBER', 'whatsapp:+919876543210')
}

# Create directories
os.makedirs(STORAGE, exist_ok=True)
os.makedirs(THUMBNAILS_DIR, exist_ok=True)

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

# Initialize folders file
if not os.path.exists(FOLDERS_FILE):
    with open(FOLDERS_FILE, 'w') as f:
        json.dump({}, f)

# Initialize bandwidth file
if not os.path.exists(BANDWIDTH_FILE):
    with open(BANDWIDTH_FILE, 'w') as f:
        json.dump({}, f)

def load_requests():
    return safe_load_json(REQUESTS_FILE, [])

def save_requests(requests):
    return safe_save_json(REQUESTS_FILE, requests)

def load_file_locks():
    return safe_load_json(FILE_LOCKS_FILE, {})

def save_file_locks(locks):
    return safe_save_json(FILE_LOCKS_FILE, locks)

def load_file_ownership():
    return safe_load_json(FILE_OWNERSHIP_FILE, {})

def save_file_ownership(ownership):
    return safe_save_json(FILE_OWNERSHIP_FILE, ownership)

def load_shared_files():
    return safe_load_json(SHARED_FILES_FILE, {})

def save_shared_files(shared):
    return safe_save_json(SHARED_FILES_FILE, shared)

def load_users():
    return safe_load_json(USERS_FILE, {})

def save_users(users):
    return safe_save_json(USERS_FILE, users)

def log_activity(action_type, username, details):
    """Log user activity"""
    try:
        activities = safe_load_json(ACTIVITY_LOG_FILE, [])
        
        activities.append({
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'type': action_type,
            'username': username,
            'details': details
        })
        
        # Keep only last 1000 activities
        if len(activities) > 1000:
            activities = activities[-1000:]
        
        safe_save_json(ACTIVITY_LOG_FILE, activities)
    except Exception as e:
        error_logger.error(f"Failed to log activity: {e}")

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
    """Check if file is an image, video, or audio"""
    ext = filename.lower().split('.')[-1]
    return ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'mp4', 'webm', 'mov', 'avi', 'mp3', 'wav', 'ogg', 'flac', 'm4a', 'aac']

def get_file_type(filename):
    """Get file type category"""
    ext = filename.lower().split('.')[-1]
    if ext in ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp', 'svg', 'ico']:
        return 'image'
    elif ext in ['mp4', 'webm', 'mov', 'avi', 'mkv', 'flv']:
        return 'video'
    elif ext in ['mp3', 'wav', 'ogg', 'flac', 'm4a', 'aac', 'wma', 'opus']:
        return 'audio'
    elif ext in ['pdf']:
        return 'pdf'
    elif ext in ['doc', 'docx', 'txt', 'rtf', 'odt']:
        return 'document'
    elif ext in ['mp3', 'wav', 'ogg', 'flac', 'm4a']:
        return 'audio'
    elif ext in ['zip', 'rar', '7z', 'tar', 'gz']:
        return 'archive'
    else:
        return 'other'

def create_thumbnail(file_path, filename):
    """Create thumbnail for image files"""
    try:
        from PIL import Image
        
        file_type = get_file_type(filename)
        if file_type != 'image':
            return None
        
        # Create thumbnail
        img = Image.open(file_path)
        img.thumbnail((200, 200))
        
        # Save thumbnail
        thumb_hash = hashlib.md5(filename.encode()).hexdigest()
        thumb_path = os.path.join(THUMBNAILS_DIR, f"{thumb_hash}.jpg")
        img.convert('RGB').save(thumb_path, 'JPEG', quality=85)
        
        return thumb_hash
    except Exception as e:
        error_logger.error(f"Thumbnail creation failed for {filename}: {e}")
        return None

def track_bandwidth(username, bytes_count, action_type):
    """Track bandwidth usage"""
    try:
        bandwidth_data = safe_load_json(BANDWIDTH_FILE, {})
        
        if username not in bandwidth_data:
            bandwidth_data[username] = {
                'upload': 0,
                'download': 0,
                'total': 0
            }
        
        if action_type == 'upload':
            bandwidth_data[username]['upload'] += bytes_count
        elif action_type == 'download':
            bandwidth_data[username]['download'] += bytes_count
        
        bandwidth_data[username]['total'] = bandwidth_data[username]['upload'] + bandwidth_data[username]['download']
        
        safe_save_json(BANDWIDTH_FILE, bandwidth_data)
    except Exception as e:
        error_logger.error(f"Bandwidth tracking failed: {e}")

def send_email_notification(to_email, subject, message):
    """Send email notification"""
    if not EMAIL_CONFIG['enabled']:
        return False
    
    try:
        msg = MIMEMultipart('alternative')
        msg['From'] = EMAIL_CONFIG['sender_email']
        msg['To'] = to_email
        msg['Subject'] = subject
        
        html_body = f"""
        <html>
        <body style="font-family: Arial, sans-serif; background: #f5f1ea; padding: 20px;">
            <div style="max-width: 600px; margin: 0 auto; background: white; padding: 30px; border-radius: 12px; box-shadow: 0 4px 16px rgba(0,0,0,0.1);">
                <h2 style="color: #d97706; margin-bottom: 20px;">☁️ MyCloud Notification</h2>
                <div style="color: #2d2d2d; line-height: 1.6;">
                    {message}
                </div>
                <hr style="border: none; border-top: 1px solid #e0d4c0; margin: 20px 0;">
                <p style="color: #999; font-size: 12px;">This is an automated message from MyCloud. Please do not reply.</p>
            </div>
        </body>
        </html>
        """
        
        msg.attach(MIMEText(html_body, 'html'))
        
        with smtplib.SMTP(EMAIL_CONFIG['smtp_server'], EMAIL_CONFIG['smtp_port']) as server:
            server.starttls()
            server.login(EMAIL_CONFIG['sender_email'], EMAIL_CONFIG['sender_password'])
            server.send_message(msg)
        
        return True
    except Exception as e:
        error_logger.error(f"Email send failed: {e}")
        return False

def send_whatsapp_message(to_number, message):
    """Send WhatsApp message using Twilio API"""
    if not WHATSAPP_CONFIG.get('enabled', False):
        return False
    
    try:
        from twilio.rest import Client
        
        account_sid = WHATSAPP_CONFIG.get('account_sid')
        auth_token = WHATSAPP_CONFIG.get('auth_token')
        from_number = WHATSAPP_CONFIG.get('from_number')
        
        if not all([account_sid, auth_token, from_number]):
            error_logger.error("WhatsApp configuration incomplete")
            return False
        
        client = Client(account_sid, auth_token)
        
        # Format message
        formatted_message = f"☁️ *MyCloud Alert*\n\n{message}"
        
        client.messages.create(
            from_=from_number,
            body=formatted_message,
            to=to_number
        )
        
        return True
    except ImportError:
        error_logger.error("Twilio package not installed. Run: pip install twilio")
        return False
    except Exception as e:
        error_logger.error(f"WhatsApp send failed: {e}")
        return False

def load_folders():
    """Load folder structure"""
    return safe_load_json(FOLDERS_FILE, {})

def save_folders(folders):
    """Save folder structure"""
    return safe_save_json(FOLDERS_FILE, folders)

def get_user_folders(username):
    """Get folders for a specific user"""
    folders = load_folders()
    return folders.get(username, [])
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
    try:
        if request.method == "POST":
            username = request.form.get("username", "").strip()
            password = request.form.get("password", "")
            
            # Validation
            if not username or not password:
                error_logger.warning(f"Login attempt with empty credentials")
                return render_template("login.html", google_available=GOOGLE_DRIVE_AVAILABLE, error="Username and password are required")
            
            # Sanitize username
            username = re.sub(r'[^\w\-\.]', '', username)
            
            users = load_users()
            
            if username in users and users[username].get("password") == password:
                session["user"] = username
                session["role"] = users[username].get("role", "user")
                session.permanent = False  # Session expires when browser closes
                
                action_logger.info(f"✓ LOGIN: {username} ({users[username]['role']})")
                log_activity('login', username, 'User logged in')
                return redirect("/choice")
            else:
                error_logger.warning(f"Failed login attempt for username: {username}")
                return render_template("login.html", google_available=GOOGLE_DRIVE_AVAILABLE, error="Invalid username or password")
        
        return render_template("login.html", google_available=GOOGLE_DRIVE_AVAILABLE)
    
    except Exception as e:
        error_logger.error(f"Login error: {e}", exc_info=True)
        return render_template("login.html", google_available=GOOGLE_DRIVE_AVAILABLE, error="An error occurred. Please try again.")

@app.route("/google/authorize")
def google_authorize():
    """Initiate Google OAuth flow - DISABLED"""
    return render_template('error.html', error='Feature Disabled', code=503, message='Google Drive integration is currently disabled. Please use local storage.'), 503
    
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
    """Handle Google OAuth callback - DISABLED"""
    return render_template('error.html', error='Feature Disabled', code=503, message='Google Drive integration is currently disabled.'), 503

@app.route("/google/callback_old")
def google_callback_old():
    """Handle Google OAuth callback - OLD VERSION"""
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
                         google_connected=google_connected, google_available=GOOGLE_DRIVE_AVAILABLE,
                         username=session.get('user'))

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
    
    # Get local files based on user role
    if session.get("role") == "private":
        local_files = get_all_files(owner_filter=session['user'])
    elif session.get("role") == "admin":
        # Special case: nistha can only see their own uploads
        if session['user'] == 'nistha':
            local_files = get_all_files(owner_filter='nistha')
        else:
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
                             approved_files=approved_files, locks=locks, google_connected=session.get('google_connected', False), users=users)

@app.route("/upload", methods=["POST"])
@login_required
def upload():
    try:
        files = request.files.getlist("file")
        file_password = request.form.get("file_password", "").strip()
        
        # Validation
        if not files or all(f.filename == '' for f in files):
            return render_template('error.html', error='No files selected', code=400, message='Please select at least one file to upload.'), 400
        
        # Check storage limit for non-admin users
        users = load_users()
        if session.get("role") != "admin":
            current_usage = get_user_storage_usage(session["user"])
            storage_limit = users.get(session["user"], {}).get("storage_limit_mb", -1)
            
            if storage_limit > 0:
                # Calculate total size of files being uploaded
                upload_size = sum(len(f.read()) for f in files) / (1024 * 1024)
                # Reset file pointers
                for f in files:
                    f.seek(0)
                
                if current_usage + upload_size > storage_limit:
                    error_msg = f"Storage limit exceeded. You have {storage_limit}MB limit, currently using {current_usage:.2f}MB. This upload would add {upload_size:.2f}MB."
                    return render_template('error.html', error='Storage Limit Exceeded', code=403, message=error_msg), 403
        
        # Create date folder
        today = datetime.now().strftime("%Y-%m-%d")
        date_folder = os.path.join(STORAGE, today)
        os.makedirs(date_folder, exist_ok=True)
        
        uploaded_count = 0
        failed_files = []
        ownership = load_file_ownership()
        locks = load_file_locks() if file_password and session.get("role") == "private" else None
        
        for f in files:
            if f.filename:
                try:
                    # Sanitize filename
                    safe_name = sanitize_filename(f.filename)
                    if not safe_name or safe_name == 'unnamed_file':
                        failed_files.append(f.filename)
                        continue
                    
                    # Check for duplicate filenames in same day
                    filepath = f"{today}/{safe_name}"
                    full_path = os.path.join(date_folder, safe_name)
                    
                    # If file exists, add number suffix
                    counter = 1
                    original_name = safe_name
                    while os.path.exists(full_path):
                        name, ext = os.path.splitext(original_name)
                        safe_name = f"{name}_{counter}{ext}"
                        filepath = f"{today}/{safe_name}"
                        full_path = os.path.join(date_folder, safe_name)
                        counter += 1
                    
                    # Save file
                    f.save(full_path)
                    
                    # Create thumbnail for images
                    thumb_hash = create_thumbnail(full_path, safe_name)
                    
                    # Track bandwidth
                    file_size = os.path.getsize(full_path)
                    track_bandwidth(session["user"], file_size, 'upload')
                    
                    # Track file ownership
                    ownership[filepath] = session["user"]
                    
                    # Save password lock if provided
                    if locks is not None:
                        locks[filepath] = {
                            "password": file_password,
                            "owner": session["user"]
                        }
                    
                    uploaded_count += 1
                except Exception as e:
                    error_logger.error(f"Failed to upload file {f.filename}: {e}")
                    failed_files.append(f.filename)
        
        # Save ownership and locks after all uploads
        if uploaded_count > 0:
            save_file_ownership(ownership)
            if locks is not None:
                save_file_locks(locks)
                action_logger.info(f"🔒 UPLOAD: {session['user']} uploaded {uploaded_count} file(s) with lock to {today}/")
                log_activity('upload', session['user'], f"Uploaded {uploaded_count} password-protected file(s)")
            else:
                action_logger.info(f"📤 UPLOAD: {session['user']} uploaded {uploaded_count} file(s) to {today}/")
                log_activity('upload', session['user'], f"Uploaded {uploaded_count} file(s)")
            
            # Send email notification to admin (non-blocking)
            try:
                if EMAIL_CONFIG.get('enabled', False):
                    file_list = '<br>'.join([f'• {f.filename}' for f in files if f.filename])
                    message = f"""
                    <p><strong>User:</strong> {session['user']}</p>
                    <p><strong>Files uploaded:</strong> {uploaded_count}</p>
                    <p><strong>Date:</strong> {today}</p>
                    <p><strong>Files:</strong></p>
                    <div style="background: #f5f1ea; padding: 10px; border-radius: 6px; margin-top: 10px;">
                        {file_list}
                    </div>
                    """
                    send_email_notification(
                        EMAIL_CONFIG.get('admin_email', 'anudeep.lokasani@gmail.com'),
                        f"📤 New Upload: {uploaded_count} file(s) from {session['user']}",
                        message
                    )
            except Exception as e:
                error_logger.error(f"Failed to send upload notification email: {e}")
                # Don't fail the upload if email fails
                pass
            
            # Send WhatsApp notification to admin (non-blocking)
            try:
                if WHATSAPP_CONFIG.get('enabled', False):
                    file_names = ', '.join([f.filename for f in files if f.filename][:3])  # First 3 files
                    if uploaded_count > 3:
                        file_names += f" and {uploaded_count - 3} more..."
                    
                    whatsapp_msg = f"📤 *New Upload*\n\nUser: {session['user']}\nFiles: {uploaded_count}\nDate: {today}\n\nFiles: {file_names}"
                    send_whatsapp_message(
                        WHATSAPP_CONFIG.get('admin_number'),
                        whatsapp_msg
                    )
            except Exception as e:
                error_logger.error(f"Failed to send WhatsApp notification: {e}")
                pass
        
        if failed_files:
            error_logger.warning(f"Failed to upload files: {failed_files}")
        
        return redirect("/upload-page")
    
    except Exception as e:
        error_logger.error(f"Upload error: {e}", exc_info=True)
        return render_template('error.html', error='Upload Failed', code=500, message='Failed to upload files. Please try again.'), 500

@app.route("/download/<path:filepath>")
@login_required
def download(filepath):
    try:
        # Validate and sanitize filepath
        filepath = validate_path(filepath)
        if not filepath:
            abort(400)
        
        # Special case: nistha can only download their own files
        if session.get('role') == 'admin' and session['user'] == 'nistha':
            ownership = load_file_ownership()
            if ownership.get(filepath) != 'nistha':
                return render_template('error.html', error='Access Denied', code=403, message='You can only download your own uploads.'), 403
        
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
        
        # Security: Check if file actually exists
        full_path = os.path.join(directory, filename)
        if not os.path.exists(full_path):
            error_logger.warning(f"File not found: {filepath}")
            abort(404)
        
        # Security: Ensure the resolved path is within STORAGE
        real_path = os.path.realpath(full_path)
        storage_path = os.path.realpath(STORAGE)
        if not real_path.startswith(storage_path):
            error_logger.error(f"Path traversal attempt: {filepath}")
            abort(403)
        
        ownership = load_file_ownership()
        
        # Admin can download any file
        if session.get("role") == "admin":
            file_size = os.path.getsize(full_path)
            track_bandwidth(session['user'], file_size, 'download')
            action_logger.info(f"📥 DOWNLOAD: admin downloaded '{filename}'")
            log_activity('download', session['user'], f"Downloaded {filename}")
            return send_from_directory(directory, filename, as_attachment=True)
        
        # Private users can download their own files without approval
        if session.get("role") == "private" and ownership.get(filepath) == session['user']:
            file_size = os.path.getsize(full_path)
            track_bandwidth(session['user'], file_size, 'download')
            action_logger.info(f"📥 DOWNLOAD: {session['user']} downloaded their file '{filename}'")
            log_activity('download', session['user'], f"Downloaded {filename}")
            return send_from_directory(directory, filename, as_attachment=True)
        
        # Check if file is shared with the user
        shared_files = load_shared_files()
        user_shared_files = shared_files.get(session['user'], [])
        
        if filepath in user_shared_files:
            file_size = os.path.getsize(full_path)
            track_bandwidth(session['user'], file_size, 'download')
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
            error_logger.warning(f"Unauthorized download attempt: {session['user']} -> {filepath}")
            return render_template('error.html', error='Access Denied', code=403, message='Please request download permission from admin.'), 403
    
    except FileNotFoundError:
        abort(404)
    except Exception as e:
        error_logger.error(f"Download error for {filepath}: {e}", exc_info=True)
        abort(500)

@app.route("/delete/<path:filepath>", methods=["POST"])
def delete(filepath):
    if "user" not in session:
        return redirect("/")
    if session.get("role") != "admin":
        return "Access denied. Only admin can delete files.", 403
    
    # Special case: nistha can only delete their own files
    if session['user'] == 'nistha':
        ownership = load_file_ownership()
        if ownership.get(filepath) != 'nistha':
            return render_template('error.html', error='Access Denied', code=403, message='You can only delete your own uploads.'), 403
    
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
    
    # Special case: nistha can only preview their own files
    if session.get('role') == 'admin' and session['user'] == 'nistha':
        ownership = load_file_ownership()
        if ownership.get(filepath) != 'nistha':
            return render_template('error.html', error='Access Denied', code=403, message='You can only preview your own uploads.'), 403
    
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
    
    # Special case: nistha can only serve their own files, EXCEPT for audio files
    if session.get('role') == 'admin' and session['user'] == 'nistha':
        ownership = load_file_ownership()
        # Allow nistha to stream all audio files
        filename = filepath.split('/')[-1] if '/' in filepath else filepath
        if get_file_type(filename) != 'audio' and ownership.get(filepath) != 'nistha':
            return "Access Denied", 403
    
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
    
    # Accept both 'filepath' and 'filename' for backwards compatibility
    filename = request.form.get("filepath") or request.form.get("filename")
    
    if not filename:
        error_logger.error(f"Download request failed: no filepath/filename provided by {session.get('user')}")
        return jsonify({"success": False, "message": "No file specified"}), 400
    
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
    
    # Send email notification to admin (non-blocking)
    try:
        message = f"""
        <p><strong>User:</strong> {session['user']}</p>
        <p><strong>File requested:</strong> {filename}</p>
        <p><strong>Time:</strong> {new_request['timestamp']}</p>
        <p style="margin-top: 15px;">Please review this request in the admin panel.</p>
        <a href="http://localhost:5000/requests" style="display: inline-block; padding: 10px 20px; background: #d97706; color: white; text-decoration: none; border-radius: 6px; margin-top: 10px;">View Requests</a>
        """
        if EMAIL_CONFIG.get('enabled', False):
            send_email_notification(
                EMAIL_CONFIG.get('admin_email', 'anudeep.lokasani@gmail.com'),
                f"🔔 Download Request: {filename} from {session['user']}",
                message
            )
    except Exception as e:
        error_logger.error(f"Failed to send download request notification email: {e}")
        # Don't fail the request if email fails
        pass
    
    # Send WhatsApp notification to admin (non-blocking)
    try:
        if WHATSAPP_CONFIG.get('enabled', False):
            whatsapp_msg = f"🔔 *Download Request*\n\nUser: {session['user']}\nFile: {filename}\nTime: {new_request['timestamp']}\n\nPlease review in admin panel."
            send_whatsapp_message(
                WHATSAPP_CONFIG.get('admin_number'),
                whatsapp_msg
            )
    except Exception as e:
        error_logger.error(f"Failed to send WhatsApp notification: {e}")
        pass
    
    # Redirect back to download page
    return redirect("/download-page")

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
    users = load_users()
    if share_with not in users:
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

@app.route("/music")
def music_page():
    if "user" not in session:
        return redirect("/")
    
    # Get all audio files - nistha can listen to all music, not just their own
    all_files = get_all_files()
    music_files = [f for f in all_files if get_file_type(f['name']) == 'audio']
    
    return render_template("music.html", files=music_files, role=session.get("role"), username=session['user'])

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

# ==================== NEW FEATURES ====================

@app.route("/api/preview/<path:filepath>")
@login_required
def api_preview(filepath):
    """Get file preview data"""
    try:
        filepath = validate_path(filepath)
        parts = filepath.split('/')
        if len(parts) == 2:
            date_folder, filename = parts
            full_path = os.path.join(STORAGE, date_folder, filename)
        else:
            abort(404)
        
        if not os.path.exists(full_path):
            abort(404)
        
        file_type = get_file_type(filename)
        mime_type, _ = mimetypes.guess_type(filename)
        
        # For images, PDFs, videos, and text files - return for preview
        if file_type in ['image', 'pdf', 'video']:
            return send_file(full_path, mimetype=mime_type or 'application/octet-stream')
        elif file_type in ['document']:
            # For text documents, try to read and return content
            try:
                with open(full_path, 'r', encoding='utf-8') as f:
                    content = f.read(10000)  # First 10KB
                return jsonify({'type': 'text', 'content': content})
            except:
                return jsonify({'type': 'unsupported'})
        else:
            return jsonify({'type': 'unsupported'})
    except Exception as e:
        error_logger.error(f"Preview error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route("/api/thumbnail/<thumb_hash>")
def get_thumbnail(thumb_hash):
    """Get thumbnail image"""
    try:
        thumb_path = os.path.join(THUMBNAILS_DIR, f"{thumb_hash}.jpg")
        if os.path.exists(thumb_path):
            return send_file(thumb_path, mimetype='image/jpeg')
        abort(404)
    except:
        abort(404)

@app.route("/api/folders", methods=["GET", "POST"])
@login_required
def manage_folders():
    """Create or get folders"""
    try:
        if request.method == "POST":
            data = request.get_json()
            folder_name = data.get('name', '').strip()
            parent_folder = data.get('parent', '')
            
            if not folder_name:
                return jsonify({'error': 'Folder name required'}), 400
            
            folders = load_folders()
            username = session['user']
            
            if username not in folders:
                folders[username] = []
            
            # Create folder structure
            folder = {
                'id': hashlib.md5(f"{username}_{folder_name}_{datetime.now()}".encode()).hexdigest()[:8],
                'name': folder_name,
                'parent': parent_folder,
                'created': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            }
            
            folders[username].append(folder)
            save_folders(folders)
            
            log_activity('create_folder', username, f"Created folder: {folder_name}")
            return jsonify({'success': True, 'folder': folder})
        else:
            folders = get_user_folders(session['user'])
            return jsonify({'folders': folders})
    except Exception as e:
        error_logger.error(f"Folder management error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route("/api/folders/<folder_id>", methods=["DELETE"])
@login_required
def delete_folder(folder_id):
    """Delete a folder"""
    try:
        folders = load_folders()
        username = session['user']
        
        if username in folders:
            folders[username] = [f for f in folders[username] if f['id'] != folder_id]
            save_folders(folders)
            log_activity('delete_folder', username, f"Deleted folder ID: {folder_id}")
            return jsonify({'success': True})
        return jsonify({'error': 'Folder not found'}), 404
    except Exception as e:
        error_logger.error(f"Folder deletion error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route("/api/bulk/delete", methods=["POST"])
@login_required
def bulk_delete():
    """Delete multiple files"""
    try:
        data = request.get_json()
        filepaths = data.get('files', [])
        
        if not filepaths:
            return jsonify({'error': 'No files specified'}), 400
        
        deleted_count = 0
        ownership = load_file_ownership()
        locks = load_file_locks()
        
        for filepath in filepaths:
            filepath = validate_path(filepath)
            parts = filepath.split('/')
            
            # Check permissions
            if session.get('role') != 'admin' and ownership.get(filepath) != session['user']:
                continue
            
            if len(parts) == 2:
                date_folder, filename = parts
                full_path = os.path.join(STORAGE, date_folder, filename)
                
                if os.path.exists(full_path):
                    os.remove(full_path)
                    if filepath in ownership:
                        del ownership[filepath]
                    if filepath in locks:
                        del locks[filepath]
                    deleted_count += 1
        
        save_file_ownership(ownership)
        save_file_locks(locks)
        log_activity('bulk_delete', session['user'], f"Deleted {deleted_count} files")
        
        return jsonify({'success': True, 'deleted': deleted_count})
    except Exception as e:
        error_logger.error(f"Bulk delete error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route("/api/bulk/download", methods=["POST"])
@login_required
def bulk_download():
    """Download multiple files as ZIP"""
    try:
        data = request.get_json()
        filepaths = data.get('files', [])
        
        if not filepaths:
            return jsonify({'error': 'No files specified'}), 400
        
        # Create ZIP in memory
        memory_file = BytesIO()
        with zipfile.ZipFile(memory_file, 'w', zipfile.ZIP_DEFLATED) as zf:
            for filepath in filepaths:
                filepath = validate_path(filepath)
                parts = filepath.split('/')
                
                if len(parts) == 2:
                    date_folder, filename = parts
                    full_path = os.path.join(STORAGE, date_folder, filename)
                    
                    if os.path.exists(full_path):
                        zf.write(full_path, filename)
        
        memory_file.seek(0)
        
        # Track bandwidth
        zip_size = len(memory_file.getvalue())
        track_bandwidth(session['user'], zip_size, 'download')
        
        return send_file(
            memory_file,
            mimetype='application/zip',
            as_attachment=True,
            download_name=f'mycloud_files_{datetime.now().strftime("%Y%m%d")}.zip'
        )
    except Exception as e:
        error_logger.error(f"Bulk download error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route("/api/search")
@login_required
def api_search():
    """Search files"""
    try:
        query = request.args.get('q', '').lower()
        file_type = request.args.get('type', 'all')
        date_from = request.args.get('from', '')
        date_to = request.args.get('to', '')
        
        ownership = load_file_ownership()
        username = session['user']
        is_admin = session.get('role') == 'admin'
        
        results = []
        
        for filepath, owner in ownership.items():
            # Filter by owner (unless admin)
            if not is_admin and owner != username:
                continue
            
            parts = filepath.split('/')
            if len(parts) != 2:
                continue
            
            date_folder, filename = parts
            
            # Filter by search query
            if query and query not in filename.lower():
                continue
            
            # Filter by file type
            if file_type != 'all' and get_file_type(filename) != file_type:
                continue
            
            # Filter by date range
            if date_from and date_folder < date_from:
                continue
            if date_to and date_folder > date_to:
                continue
            
            results.append({
                'path': filepath,
                'name': filename,
                'date': date_folder,
                'owner': owner,
                'type': get_file_type(filename)
            })
        
        return jsonify({'results': results, 'count': len(results)})
    except Exception as e:
        error_logger.error(f"Search error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route("/api/bandwidth")
@login_required
def get_bandwidth():
    """Get bandwidth usage stats"""
    try:
        bandwidth_data = safe_load_json(BANDWIDTH_FILE, {})
        username = session['user']
        
        user_bandwidth = bandwidth_data.get(username, {
            'upload': 0,
            'download': 0,
            'total': 0
        })
        
        # Format to MB
        stats = {
            'upload_mb': round(user_bandwidth.get('upload', 0) / (1024 * 1024), 2),
            'download_mb': round(user_bandwidth.get('download', 0) / (1024 * 1024), 2),
            'total_mb': round(user_bandwidth.get('total', 0) / (1024 * 1024), 2)
        }
        
        return jsonify(stats)
    except Exception as e:
        error_logger.error(f"Bandwidth stats error: {e}")
        return jsonify({'error': str(e)}), 500

@app.route("/logout")
def logout():
    user = session.get('user')
    if user:
        action_logger.info(f"👋 LOGOUT: {user}")
        log_activity('logout', user, 'User logged out')
    session.clear()
    return redirect("/")

# ====================
# ERROR HANDLERS
# ====================

@app.errorhandler(404)
def not_found_error(error):
    error_logger.warning(f"404 error: {request.url}")
    return render_template('error.html', error='Page not found', code=404, message='The requested page could not be found.'), 404

@app.errorhandler(403)
def forbidden_error(error):
    error_logger.warning(f"403 error: {request.url} - User: {session.get('user', 'anonymous')}")
    return render_template('error.html', error='Access Denied', code=403, message='You do not have permission to access this resource.'), 403

@app.errorhandler(500)
def internal_error(error):
    error_logger.error(f"500 error: {error}", exc_info=True)
    return render_template('error.html', error='Internal Server Error', code=500, message='Something went wrong. Our team has been notified.'), 500

@app.errorhandler(413)
def request_entity_too_large(error):
    error_logger.warning(f"413 error: File too large - User: {session.get('user', 'anonymous')}")
    return render_template('error.html', error='File Too Large', code=413, message='The uploaded file exceeds the maximum allowed size of 500MB.'), 413

@app.errorhandler(Exception)
def handle_exception(error):
    error_logger.error(f"Unhandled exception: {error}", exc_info=True)
    return render_template('error.html', error='Unexpected Error', code=500, message='An unexpected error occurred. Please try again later.'), 500

if __name__ == "__main__":
    try:
        # Create required directories
        os.makedirs(STORAGE, exist_ok=True)
        os.makedirs(os.path.join(os.path.dirname(__file__), 'thumbnails'), exist_ok=True)
        
        action_logger.info("🚀 Starting MyCloud application...")
        action_logger.info(f"📁 Storage path: {STORAGE}")
        action_logger.info(f"🔐 Session security: Enabled")
        
        port = int(os.environ.get('PORT', 5000))
        debug = os.environ.get('DEBUG', 'True') == 'True'
        
        if debug:
            action_logger.warning("⚠️  Running in DEBUG mode - not suitable for production!")
        
        app.run(host='0.0.0.0', port=port, debug=debug)
    except Exception as e:
        error_logger.critical(f"Failed to start application: {e}", exc_info=True)
        print(f"❌ Failed to start: {e}")

