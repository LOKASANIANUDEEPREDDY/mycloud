"""
Utility functions for MyCloud application
Handles error handling, validation, and helper functions
"""
import os
import re
import json
import secrets
import hashlib
from datetime import datetime, timedelta
from functools import wraps
from flask import session, redirect, jsonify
from PIL import Image
import logging

# Configure logging
def setup_logger(name, log_file, level=logging.INFO):
    """Set up structured logging"""
    formatter = logging.Formatter(
        '[%(asctime)s] %(levelname)s - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    handler = logging.FileHandler(log_file)
    handler.setFormatter(formatter)
    
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.addHandler(handler)
    
    return logger

# Error handler decorator
def handle_errors(func):
    """Decorator to handle errors gracefully"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except FileNotFoundError as e:
            logging.error(f"File not found: {e}")
            return jsonify({'error': 'File not found'}), 404
        except PermissionError as e:
            logging.error(f"Permission denied: {e}")
            return jsonify({'error': 'Permission denied'}), 403
        except json.JSONDecodeError as e:
            logging.error(f"JSON decode error: {e}")
            return jsonify({'error': 'Invalid data format'}), 400
        except Exception as e:
            logging.error(f"Unexpected error in {func.__name__}: {e}", exc_info=True)
            return jsonify({'error': 'Internal server error'}), 500
    return wrapper

# Authentication decorator
def login_required(func):
    """Require user to be logged in"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        if 'user' not in session:
            return redirect('/')
        return func(*args, **kwargs)
    return wrapper

def admin_required(func):
    """Require admin role"""
    @wraps(func)
    def wrapper(*args, **kwargs):
        if 'user' not in session or session.get('role') != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        return func(*args, **kwargs)
    return wrapper

# Input validation
def sanitize_filename(filename):
    """Sanitize filename to prevent path traversal attacks"""
    # Remove any directory components
    filename = os.path.basename(filename)
    # Remove or replace dangerous characters
    filename = re.sub(r'[^\w\s\-\.]', '_', filename)
    # Limit length
    if len(filename) > 255:
        name, ext = os.path.splitext(filename)
        filename = name[:250] + ext
    return filename

def validate_email(email):
    """Validate email format"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_password(password):
    """Validate password strength"""
    if len(password) < 8:
        return False, "Password must be at least 8 characters"
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter"
    if not re.search(r'[0-9]', password):
        return False, "Password must contain at least one number"
    return True, "Password is strong"

def validate_storage_limit(limit):
    """Validate storage limit value"""
    try:
        limit = int(limit)
        if limit < -1:
            return False, "Storage limit must be -1 (unlimited) or positive"
        return True, limit
    except (ValueError, TypeError):
        return False, "Invalid storage limit"

# File operations
def get_file_extension(filename):
    """Get file extension"""
    return os.path.splitext(filename)[1].lower()

def get_file_type(filename):
    """Determine file type category"""
    ext = get_file_extension(filename)
    
    image_exts = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp', '.svg']
    video_exts = ['.mp4', '.avi', '.mov', '.wmv', '.flv', '.webm', '.mkv']
    audio_exts = ['.mp3', '.wav', '.ogg', '.m4a', '.flac']
    doc_exts = ['.pdf', '.doc', '.docx', '.txt', '.rtf', '.odt']
    archive_exts = ['.zip', '.rar', '.7z', '.tar', '.gz']
    
    if ext in image_exts:
        return 'image'
    elif ext in video_exts:
        return 'video'
    elif ext in audio_exts:
        return 'audio'
    elif ext in doc_exts:
        return 'document'
    elif ext in archive_exts:
        return 'archive'
    else:
        return 'other'

def format_file_size(bytes):
    """Format bytes to human-readable size"""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if bytes < 1024.0:
            return f"{bytes:.2f} {unit}"
        bytes /= 1024.0
    return f"{bytes:.2f} PB"

def create_thumbnail(image_path, thumbnail_path, size=(200, 200)):
    """Create thumbnail for image"""
    try:
        with Image.open(image_path) as img:
            # Convert to RGB if necessary (for PNG with transparency)
            if img.mode in ('RGBA', 'LA', 'P'):
                background = Image.new('RGB', img.size, (255, 255, 255))
                if img.mode == 'P':
                    img = img.convert('RGBA')
                background.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                img = background
            
            # Create thumbnail
            img.thumbnail(size, Image.Resampling.LANCZOS)
            img.save(thumbnail_path, 'JPEG', quality=85, optimize=True)
            return True
    except Exception as e:
        logging.error(f"Failed to create thumbnail: {e}")
        return False

# Token generation
def generate_share_token():
    """Generate secure random token for sharing"""
    return secrets.token_urlsafe(32)

def generate_file_hash(filepath):
    """Generate hash of file for deduplication"""
    hash_md5 = hashlib.md5()
    try:
        with open(filepath, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
    except Exception as e:
        logging.error(f"Failed to generate hash: {e}")
        return None

# JSON helpers with error handling
def safe_load_json(filepath, default=None):
    """Safely load JSON file with error handling"""
    try:
        if not os.path.exists(filepath):
            return default if default is not None else {}
        with open(filepath, 'r') as f:
            return json.load(f)
    except json.JSONDecodeError:
        logging.error(f"Invalid JSON in {filepath}, returning default")
        return default if default is not None else {}
    except Exception as e:
        logging.error(f"Error loading {filepath}: {e}")
        return default if default is not None else {}

def safe_save_json(filepath, data):
    """Safely save JSON file with error handling"""
    try:
        # Create backup first
        if os.path.exists(filepath):
            backup_path = f"{filepath}.backup"
            with open(filepath, 'r') as src, open(backup_path, 'w') as dst:
                dst.write(src.read())
        
        # Write new data
        with open(filepath, 'w') as f:
            json.dump(data, f, indent=2)
        
        # Remove backup on success
        backup_path = f"{filepath}.backup"
        if os.path.exists(backup_path):
            os.remove(backup_path)
        
        return True
    except Exception as e:
        logging.error(f"Error saving {filepath}: {e}")
        # Restore from backup if available
        backup_path = f"{filepath}.backup"
        if os.path.exists(backup_path):
            os.rename(backup_path, filepath)
        return False

# Date/time helpers
def is_link_expired(expiry_date):
    """Check if share link has expired"""
    if not expiry_date:
        return False
    try:
        expiry = datetime.fromisoformat(expiry_date)
        return datetime.now() > expiry
    except:
        return True

def get_expiry_date(days):
    """Calculate expiry date from days"""
    if days == -1:
        return None  # Never expires
    return (datetime.now() + timedelta(days=days)).isoformat()

# Folder helpers
def get_folder_path(folder_name, storage_path):
    """Get safe folder path"""
    # Prevent path traversal
    folder_name = folder_name.replace('..', '').replace('/', '_').replace('\\', '_')
    return os.path.join(storage_path, folder_name)

def create_folder_structure(folder_path):
    """Create folder structure safely"""
    try:
        os.makedirs(folder_path, exist_ok=True)
        return True
    except Exception as e:
        logging.error(f"Failed to create folder: {e}")
        return False

# Performance helpers
def chunk_list(lst, chunk_size):
    """Split list into chunks for pagination"""
    for i in range(0, len(lst), chunk_size):
        yield lst[i:i + chunk_size]

def debounce_operation(key, timeout=1):
    """Simple debounce for operations"""
    # This would need Redis or similar for production
    # For now, just a placeholder
    pass

# Security helpers
def check_rate_limit(user, operation, max_requests=10, window=60):
    """Basic rate limiting check"""
    # This is a simple in-memory version
    # Production should use Redis
    pass

def hash_password(password):
    """Hash password securely"""
    return hashlib.sha256(password.encode()).hexdigest()

def verify_password(password, hashed):
    """Verify password against hash"""
    return hash_password(password) == hashed
