# WhatsApp Notification Setup Guide

## ✅ WhatsApp Alerts for MyCloud

Get instant WhatsApp messages when:
- 📤 Any user uploads files
- 🔔 Any user requests a download

---

## Setup Instructions

### Step 1: Create Twilio Account (Free)

1. Go to: https://www.twilio.com/try-twilio
2. Sign up for free trial (no credit card required for trial)
3. Verify your phone number
4. You get **$15 free credit** for testing

### Step 2: Get WhatsApp Sandbox Access

1. After login, go to: https://console.twilio.com/
2. In left menu, click: **Messaging** → **Try it out** → **Send a WhatsApp message**
3. Follow the instructions to join sandbox:
   - Send WhatsApp message to: **+1 415 523 8886**
   - Message text: **join <your-sandbox-code>**
   - Example: `join happy-elephant`
4. You'll receive confirmation: "Sandbox Joined!"

### Step 3: Get Your Credentials

1. Go to: https://console.twilio.com/
2. Find your **Account SID** (starts with AC...)
3. Find your **Auth Token** (click 👁️ to reveal)
4. Copy both values

### Step 4: Update WhatsApp Configuration

Open `app.py` and find `WHATSAPP_CONFIG` (around line 209):

```python
WHATSAPP_CONFIG = {
    'enabled': True,  # ⚠️ Change to True
    'account_sid': 'ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx',  # ⚠️ Paste your Account SID
    'auth_token': 'your-auth-token-here',  # ⚠️ Paste your Auth Token
    'from_number': 'whatsapp:+14155238886',  # Already correct ✅
    'admin_number': 'whatsapp:+919876543210'  # ⚠️ Update with YOUR number
}
```

**Important:** 
- `admin_number` must include country code
- Format: `whatsapp:+[country code][number]`
- Example India: `whatsapp:+919876543210`
- Example USA: `whatsapp:+15551234567`

### Step 5: Install Twilio Package

```bash
pip install twilio
```

### Step 6: Restart Application

```bash
# Stop the app (Ctrl+C)
python app.py
```

---

## Testing WhatsApp Notifications

### Test 1: Upload Notification
1. Login as any user
2. Upload a file
3. Check your WhatsApp
4. Should receive message like:

```
☁️ MyCloud Alert

📤 New Upload

User: user1
Files: 1
Date: 2026-01-14

Files: document.pdf
```

### Test 2: Download Request Notification
1. Login as regular user
2. Request download for a file
3. Check your WhatsApp
4. Should receive message like:

```
☁️ MyCloud Alert

🔔 Download Request

User: user1
File: document.pdf
Time: 2026-01-14 16:30:15

Please review in admin panel.
```

---

## WhatsApp Message Format

### Upload Notification
```
☁️ MyCloud Alert

📤 New Upload

User: username
Files: 3
Date: 2026-01-14

Files: file1.pdf, file2.jpg, file3.docx
```

### Download Request Notification
```
☁️ MyCloud Alert

🔔 Download Request

User: username
File: document.pdf
Time: 2026-01-14 16:30:15

Please review in admin panel.
```

---

## Pricing & Limits

### Free Trial
- **$15 credit** (free)
- Approx **1,000 WhatsApp messages**
- Valid for trial period
- Can only send to verified numbers

### After Trial
- **$0.005 per message** (half cent)
- 1,000 messages = **$5**
- Pay as you go
- Can send to any number

### Verify Additional Numbers (During Trial)
1. Go to: https://console.twilio.com/us1/develop/phone-numbers/manage/verified
2. Click "Add a new number"
3. Enter number with country code
4. Verify with SMS code

---

## Troubleshooting

### Error: "Twilio package not installed"
```bash
pip install twilio
```

### Error: "WhatsApp configuration incomplete"
Check that you've set:
- ✅ account_sid
- ✅ auth_token
- ✅ from_number
- ✅ admin_number

### Not Receiving Messages?

**Check 1: Sandbox Joined?**
- Send: `join <sandbox-code>` to +1 415 523 8886
- Wait for confirmation

**Check 2: Correct Number Format?**
- Must include `whatsapp:` prefix
- Must include country code with +
- Example: `whatsapp:+919876543210`

**Check 3: Trial Number Verified?**
- During trial, can only send to verified numbers
- Verify at: https://console.twilio.com/us1/develop/phone-numbers/manage/verified

**Check 4: Enabled in Config?**
```python
'enabled': True,  # Must be True
```

### Message Sent But Not Received?

1. Check Twilio logs: https://console.twilio.com/us1/monitor/logs/sms
2. Look for failed messages
3. Check error descriptions

---

## Advanced Configuration

### Multiple Admin Numbers
To send to multiple WhatsApp numbers, modify the code:

```python
# In app.py, update send_whatsapp_message calls:
admin_numbers = [
    'whatsapp:+919876543210',
    'whatsapp:+918765432109'
]

for number in admin_numbers:
    send_whatsapp_message(number, whatsapp_msg)
```

### Custom Message Templates
Modify message format in app.py:

**Upload message:** Line ~835
```python
whatsapp_msg = f"📤 *New Upload*\n\nUser: {session['user']}\n..."
```

**Download request message:** Line ~1088
```python
whatsapp_msg = f"🔔 *Download Request*\n\nUser: {session['user']}\n..."
```

### Disable Specific Notifications

**Disable Upload WhatsApp (keep download request):**
```python
# Comment out WhatsApp block in upload function (line ~825-840)
```

**Disable Download Request WhatsApp (keep upload):**
```python
# Comment out WhatsApp block in request_download function (line ~1080-1095)
```

---

## Alternative: WhatsApp Business API

For production use with higher volumes:
1. Apply for WhatsApp Business API: https://business.whatsapp.com/
2. More expensive but official
3. Can send template messages
4. Better for large scale

---

## Security Notes

⚠️ **Never commit credentials to Git!**

### Use Environment Variables (Recommended)
```python
WHATSAPP_CONFIG = {
    'enabled': True,
    'account_sid': os.environ.get('TWILIO_ACCOUNT_SID'),
    'auth_token': os.environ.get('TWILIO_AUTH_TOKEN'),
    'from_number': 'whatsapp:+14155238886',
    'admin_number': os.environ.get('WHATSAPP_ADMIN_NUMBER')
}
```

Set environment variables:
```bash
# Windows
set TWILIO_ACCOUNT_SID=ACxxxxxxxx
set TWILIO_AUTH_TOKEN=your-token
set WHATSAPP_ADMIN_NUMBER=whatsapp:+919876543210

# Linux/Mac
export TWILIO_ACCOUNT_SID=ACxxxxxxxx
export TWILIO_AUTH_TOKEN=your-token
export WHATSAPP_ADMIN_NUMBER=whatsapp:+919876543210
```

---

## Setup Checklist

- [ ] Created Twilio account
- [ ] Joined WhatsApp sandbox
- [ ] Copied Account SID
- [ ] Copied Auth Token
- [ ] Updated `account_sid` in app.py
- [ ] Updated `auth_token` in app.py
- [ ] Updated `admin_number` with your WhatsApp
- [ ] Set `enabled: True`
- [ ] Installed twilio package (`pip install twilio`)
- [ ] Restarted application
- [ ] Tested upload notification
- [ ] Tested download request notification

---

## Success Confirmation

When working, you'll see in app logs:
```
[16:30:15] 📤 UPLOAD: user1 uploaded 1 file(s) to 2026-01-14/
[16:30:16] ✓ WhatsApp sent to whatsapp:+919876543210
```

And receive WhatsApp message within **1-2 seconds**!

---

**Status:** WhatsApp integration ready! Just add your Twilio credentials and phone number.
**Cost:** FREE for first 1,000 messages (trial)
**Delivery:** Instant (1-2 seconds)
