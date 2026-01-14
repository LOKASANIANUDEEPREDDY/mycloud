# MyCloud - Personal Cloud Storage Application

A modern, Apple-inspired cloud storage web application built with Flask that allows users to upload, download, and manage files with advanced features like Google Drive integration, file sharing, and admin controls.

## ✨ Features

### User Features
- 📤 **File Upload** - Upload single or multiple files with drag-and-drop support
- 📥 **File Download** - Download files with permission-based access control
- 🔒 **Password Protection** - Private users can password-protect their files
- 👥 **File Sharing** - Access files shared with you by admin
- 🎨 **Dark Mode** - Beautiful Apple-style glassmorphism UI with dark theme
- 📊 **Dashboard** - View storage statistics and file analytics
- 🕒 **Recent Files** - Quick access to recently uploaded files
- ⭐ **Favorites** - Star important files (coming soon)
- 🗑️ **Trash** - Recover deleted files (coming soon)

### Admin Features
- 👥 **User Management** - Create and delete user accounts
- 💾 **Storage Limits** - Set custom storage quotas per user
- 📊 **Usage Analytics** - View total storage usage across all users
- 📝 **Activity Log** - Monitor all upload/download activities
- 🔓 **File Sharing** - Share files with specific users
- 🔑 **Full Access** - Download any file without restrictions

### Google Drive Integration
- 🔗 **OAuth2 Authentication** - Secure Google account connection
- 📁 **Drive Access** - View your Google Drive files
- 🔄 **Sync Support** - Access both local and Drive files in one place

## 🚀 Installation

### Prerequisites
- Python 3.8+
- pip package manager

### Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/yourusername/mycloud.git
   cd mycloud
   ```

2. **Create a virtual environment**
   ```bash
   python -m venv .venv
   .venv\Scripts\activate  # On Windows
   # source .venv/bin/activate  # On macOS/Linux
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Initialize required JSON files**
   Create these files in the project root:
   
   `users.json`:
   ```json
   {
     "admin": {
       "password": "admin123",
       "role": "admin",
       "storage_limit_mb": -1
     }
   }
   ```
   
   Other required files: `download_requests.json`, `file_locks.json`, `file_ownership.json`, `shared_files.json`, `activity_log.json`

5. **Configure Google Drive (Optional)**
   - Get OAuth2 credentials from [Google Cloud Console](https://console.cloud.google.com/)
   - Update `GOOGLE_CLIENT_SECRETS` in `app.py` with your credentials

6. **Run the application**
   ```bash
   python app.py
   ```

7. **Access the application**
   Open your browser and go to `http://localhost:5000`

## 📖 Usage

### Default Users
- **Admin**: `anudeep` / `1101`
- **User**: `user1` / `user1pass`
- **Private User**: `user3` / `user3pass`

### User Roles
- **Admin** - Full access to all features, user management, and file sharing
- **User** - Can upload files and request downloads (requires admin approval)
- **Private** - Can upload/download own files with optional password protection

## 🛠️ Technology Stack

- **Backend**: Flask 3.0.0
- **Frontend**: HTML5, CSS3, JavaScript
- **Storage**: File-based with JSON metadata
- **Authentication**: Session-based
- **Styling**: Custom Apple-inspired glassmorphism design
- **APIs**: Google Drive API (optional)

## 📁 Project Structure

```
mycloud/
├── app.py                      # Main Flask application
├── wsgi.py                     # WSGI entry point
├── requirements.txt            # Python dependencies
├── static/
│   ├── apple-style.css        # Main stylesheet
│   └── dark-mode.js           # Dark mode toggle
├── templates/
│   ├── login.html             # Login page
│   ├── choice.html            # Main menu
│   ├── upload.html            # File upload interface
│   ├── download.html          # File download/management
│   ├── admin_panel.html       # Admin dashboard
│   └── ...                    # Other templates
└── storage/                   # User uploaded files (organized by date)
```

## 🔒 Security Features

- Session-based authentication
- Password-protected file uploads for private users
- Role-based access control
- Storage quota enforcement
- Activity logging for audit trails

## 🤝 Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## 📝 License

This project is licensed under the MIT License.

## 👨‍💻 Author

Created with ❤️ by Anudeep

---
**Note**: Remember to keep your `users.json` and other data files secure and never commit them to public repositories.


1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the app:
```bash
python app.py
```

3. Open browser to: http://localhost:5000

## Default Users
- Username: `admin` / Password: `admin123`
- Username: `user1` / Password: `1234`

## Deploy to Render.com

1. Push this code to GitHub
2. Go to https://render.com and sign up
3. Click "New +" → "Web Service"
4. Connect your GitHub repository
5. Configure:
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `gunicorn app:app`
6. Click "Create Web Service"

Your app will be live at: `https://your-app-name.onrender.com`

## Deploy with ngrok (Quick Testing)

1. Download ngrok from https://ngrok.com
2. Run your Flask app: `python app.py`
3. In another terminal: `ngrok http 5000`
4. Share the generated URL
