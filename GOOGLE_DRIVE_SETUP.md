# Google Drive Integration Setup Guide

Follow these steps to enable Google Drive integration in your MyCloud app:

## Step 1: Create Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Click **"Create Project"**
3. Enter project name: **"MyCloud Drive Integration"**
4. Click **Create**

## Step 2: Enable Google Drive API

1. In the left sidebar, click **"APIs & Services"** → **"Library"**
2. Search for **"Google Drive API"**
3. Click on it and press **"Enable"**

## Step 3: Create OAuth Credentials

1. Go to **"APIs & Services"** → **"Credentials"**
2. Click **"Create Credentials"** → **"OAuth client ID"**
3. If prompted, configure the consent screen:
   - User Type: **External**
   - App name: **MyCloud**
   - User support email: Your email
   - Developer contact: Your email
   - Click **Save and Continue** through all steps
   
4. Back to Create OAuth client ID:
   - Application type: **Web application**
   - Name: **MyCloud Web Client**
   - Authorized redirect URIs: 
     - `http://localhost:5000/google/callback`
     - If using ngrok, add: `https://your-ngrok-url.ngrok-free.dev/google/callback`
   - Click **Create**

5. **Download JSON** or copy the Client ID and Client Secret

## Step 4: Update app.py

Open `app.py` and find this section (around line 15):

```python
GOOGLE_CLIENT_SECRETS = {
    "web": {
        "client_id": "YOUR_CLIENT_ID.apps.googleusercontent.com",
        "client_secret": "YOUR_CLIENT_SECRET",
        ...
    }
}
```

Replace:
- `YOUR_CLIENT_ID` with your actual Client ID
- `YOUR_CLIENT_SECRET` with your actual Client Secret

## Step 5: Install Required Packages

Run in terminal:
```powershell
pip install google-auth google-auth-oauthlib google-auth-httplib2 google-api-python-client
```

Or use:
```powershell
pip install -r requirements.txt
```

## Step 6: Update Redirect URI for ngrok (Optional)

If using ngrok with a different URL each time:

1. Start ngrok: `C:\Users\indra\Downloads\ngrok.exe http 5000`
2. Copy the ngrok URL (e.g., `https://abc123.ngrok-free.dev`)
3. Go to Google Cloud Console → Credentials
4. Edit your OAuth client
5. Add the new redirect URI: `https://abc123.ngrok-free.dev/google/callback`
6. Click **Save**

## Step 7: Test the Integration

1. Restart your Flask app: `python app.py`
2. Go to the login page
3. Click **"Sign in with Google Drive"**
4. Allow permissions when prompted
5. You'll be redirected back to the choice page
6. Navigate to Download Files - you should see your Google Drive files!

## Features Available:

✅ View Google Drive files in the download page
✅ Files are marked with a blue "Drive" badge
✅ Click "View in Drive" to open files in Google Drive
✅ Connect/disconnect Google Drive anytime
✅ Drive files shown alongside local files

## Troubleshooting:

**Error: "redirect_uri_mismatch"**
- Make sure the redirect URI in Google Console matches exactly
- Include `/google/callback` at the end
- Check http vs https

**Error: "invalid_client"**
- Verify Client ID and Client Secret are correct in app.py
- Check for extra spaces or quotes

**No Drive files showing**
- Check if connection was successful (green banner on choice page)
- Look for errors in the terminal
- Ensure Google Drive API is enabled

**Access denied**
- Make sure you clicked "Allow" during OAuth
- Check OAuth consent screen is configured
- Try disconnecting and reconnecting

## Security Notes:

⚠️ Never commit `client_secrets.json` or credentials to Git
⚠️ Keep your Client Secret private
⚠️ For production, use environment variables instead of hardcoded secrets
