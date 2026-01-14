# Email Notification Setup Guide

## Admin Email Configured ✅
**Admin Email:** anudeep.lokasani@gmail.com

## Email Notifications Enabled For:
1. ✅ **File Uploads** - Admin receives email when any user uploads files
2. ✅ **Download Requests** - Admin receives email when any user requests a download

## Setup Instructions

### Step 1: Enable Gmail App Password

1. Go to your Google Account: https://myaccount.google.com/
2. Click on **Security** in the left panel
3. Enable **2-Step Verification** if not already enabled
4. Under "How you sign in to Google", click **App passwords**
5. Select app: **Mail**
6. Select device: **Other (Custom name)**
7. Enter name: **MyCloud**
8. Click **Generate**
9. Copy the 16-character password (e.g., `abcd efgh ijkl mnop`)

### Step 2: Update Email Configuration in app.py

Open `app.py` and update the `EMAIL_CONFIG` section (around line 200):

```python
EMAIL_CONFIG = {
    'enabled': True,  # Already enabled ✅
    'smtp_server': 'smtp.gmail.com',  # Already configured ✅
    'smtp_port': 587,  # Already configured ✅
    'sender_email': 'your-actual-email@gmail.com',  # ⚠️ UPDATE THIS
    'sender_password': 'your-16-char-app-password',  # ⚠️ UPDATE THIS
    'admin_email': 'anudeep.lokasani@gmail.com'  # Already configured ✅
}
```

**Replace:**
- `'your-actual-email@gmail.com'` → Your Gmail address (e.g., `mycloud.notifications@gmail.com`)
- `'your-16-char-app-password'` → The app password from Step 1 (e.g., `abcdefghijklmnop`)

### Step 3: Restart the Application

```bash
# Stop the current server (Ctrl+C)
# Start again
python app.py
```

## Email Notification Details

### When User Uploads Files
**Email Subject:** 📤 New Upload: 3 file(s) from john_doe

**Email Content:**
- User name
- Number of files uploaded
- Upload date
- List of filenames

### When User Requests Download
**Email Subject:** 🔔 Download Request: document.pdf from john_doe

**Email Content:**
- User name
- Requested filename
- Request timestamp
- Link to admin panel to approve/reject

## Testing Email Notifications

1. **Test Upload Notification:**
   - Login as a non-admin user
   - Upload a file
   - Check anudeep.lokasani@gmail.com inbox
   - Should receive email within seconds

2. **Test Download Request Notification:**
   - Login as a regular user (non-admin)
   - Request download for a file
   - Check anudeep.lokasani@gmail.com inbox
   - Should receive email with "View Requests" button

## Troubleshooting

### Email Not Sending?

**Check 1: Verify credentials**
```python
# In app.py, temporarily add this to test:
result = send_email_notification(
    'anudeep.lokasani@gmail.com',
    'Test Email',
    'If you receive this, email is working!'
)
print(f"Email sent: {result}")
```

**Check 2: Check error logs**
```bash
# Look at app.log for email errors
cat app.log | grep "email"
```

**Check 3: Gmail Security**
- Make sure "Less secure app access" is OFF (we use App Password instead)
- Check if Gmail is blocking sign-in attempts
- Verify 2-Step Verification is enabled

**Check 4: Firewall/Network**
- Port 587 must be open for SMTP
- Some networks block SMTP - try different network

### Common Errors

**Error: "Username and Password not accepted"**
- Wrong app password - regenerate and try again
- Wrong sender_email - must match the Gmail account

**Error: "Connection timed out"**
- Port 587 blocked by firewall
- Try port 465 with SSL instead

**Error: "Authentication failed"**
- 2-Step Verification not enabled
- App password not generated correctly

## Email Template Customization

You can customize the email HTML in the `send_email_notification` function (around line 370 in app.py).

Current template includes:
- MyCloud header with cloud icon
- Orange (#d97706) color theme
- Responsive design
- Apple-style glassmorphism

## Alternative SMTP Providers

If Gmail doesn't work, you can use:

### Outlook/Hotmail
```python
'smtp_server': 'smtp-mail.outlook.com',
'smtp_port': 587,
```

### Yahoo Mail
```python
'smtp_server': 'smtp.mail.yahoo.com',
'smtp_port': 587,
```

### Custom SMTP Server
```python
'smtp_server': 'mail.yourdomain.com',
'smtp_port': 587,  # or 465 for SSL
```

## Security Notes

⚠️ **Never commit app password to Git!**

Use environment variables instead:
```python
'sender_password': os.environ.get('MYCLOUD_EMAIL_PASSWORD', 'fallback'),
```

Then set environment variable:
```bash
# Windows
set MYCLOUD_EMAIL_PASSWORD=your-app-password

# Linux/Mac
export MYCLOUD_EMAIL_PASSWORD=your-app-password
```

## Success Checklist

- [ ] Gmail App Password generated
- [ ] sender_email updated in EMAIL_CONFIG
- [ ] sender_password updated in EMAIL_CONFIG
- [ ] Application restarted
- [ ] Test upload performed
- [ ] Admin email received for upload
- [ ] Test download request made
- [ ] Admin email received for request

---

**Status:** Email notifications are configured and ready to use!
**Admin Email:** anudeep.lokasani@gmail.com ✅
**Enabled:** Yes ✅

Just update the sender credentials and restart the app!
