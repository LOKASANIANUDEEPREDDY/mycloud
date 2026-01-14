"""
Configuration settings for MyCloud application
"""
import os

class Config:
    """Base configuration"""
    # Flask
    SECRET_KEY = os.environ.get('SECRET_KEY', 'secret123')
    DEBUG = os.environ.get('DEBUG', 'True') == 'True'
    
    # File Storage
    STORAGE_PATH = os.path.join(os.path.dirname(__file__), "storage")
    THUMBNAILS_PATH = os.path.join(os.path.dirname(__file__), "thumbnails")
    MAX_CONTENT_LENGTH = 500 * 1024 * 1024  # 500MB max file size
    
    # Data Files
    USERS_FILE = os.path.join(os.path.dirname(__file__), "users.json")
    REQUESTS_FILE = os.path.join(os.path.dirname(__file__), "download_requests.json")
    FILE_LOCKS_FILE = os.path.join(os.path.dirname(__file__), "file_locks.json")
    FILE_OWNERSHIP_FILE = os.path.join(os.path.dirname(__file__), "file_ownership.json")
    SHARED_FILES_FILE = os.path.join(os.path.dirname(__file__), "shared_files.json")
    ACTIVITY_LOG_FILE = os.path.join(os.path.dirname(__file__), "activity_log.json")
    FOLDERS_FILE = os.path.join(os.path.dirname(__file__), "folders.json")
    SHARE_LINKS_FILE = os.path.join(os.path.dirname(__file__), "share_links.json")
    
    # Email Configuration
    MAIL_SERVER = os.environ.get('MAIL_SERVER', 'smtp.gmail.com')
    MAIL_PORT = int(os.environ.get('MAIL_PORT', 587))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME', '')
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD', '')
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER', 'noreply@mycloud.com')
    
    # Cache Configuration
    CACHE_TYPE = 'SimpleCache'
    CACHE_DEFAULT_TIMEOUT = 300
    
    # Rate Limiting
    RATELIMIT_STORAGE_URL = 'memory://'
    RATELIMIT_DEFAULT = "100 per hour"
    
    # Thumbnails
    THUMBNAIL_SIZE = (200, 200)
    GENERATE_THUMBNAILS = True
    
    # Share Links
    DEFAULT_LINK_EXPIRY_DAYS = 7
    MAX_LINK_EXPIRY_DAYS = 365
    
    # Google Drive (if available)
    GOOGLE_CLIENT_SECRETS = {
        "web": {
            "client_id": os.environ.get('GOOGLE_CLIENT_ID', 'YOUR_CLIENT_ID.apps.googleusercontent.com'),
            "client_secret": os.environ.get('GOOGLE_CLIENT_SECRET', 'YOUR_CLIENT_SECRET'),
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": ["http://localhost:5000/google/callback"]
        }
    }
    GOOGLE_SCOPES = [
        'https://www.googleapis.com/auth/drive.readonly',
        'https://www.googleapis.com/auth/drive.file'
    ]
    
    # Pagination
    FILES_PER_PAGE = 50
    ACTIVITIES_PER_PAGE = 100
    
    # File Type Icons
    FILE_ICONS = {
        'image': '🖼️',
        'video': '🎥',
        'audio': '🎵',
        'document': '📄',
        'archive': '📦',
        'other': '📁'
    }
    
    # Admin Email (for notifications)
    ADMIN_EMAIL = os.environ.get('ADMIN_EMAIL', '')
    
    # Performance
    ENABLE_GZIP = True
    JSON_SORT_KEYS = False
    
    # Security
    SESSION_COOKIE_SECURE = False  # Set to True in production with HTTPS
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    PERMANENT_SESSION_LIFETIME = 3600  # 1 hour
    
    # Logging
    LOG_FILE = os.path.join(os.path.dirname(__file__), "app.log")
    LOG_LEVEL = 'INFO'

class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True

class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False
    SESSION_COOKIE_SECURE = True
    
config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
