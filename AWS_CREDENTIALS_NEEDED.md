# AWS Credentials Needed - Copy This Information

## ✅ RTSP Camera Connected
Your RTSP stream is configured and connected:
- **URL:** `rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0`

## 🔑 AWS Information Required

To get the system fully working, I need **EXACTLY** these 3 pieces of information from you:

### 1. AWS Access Key ID
- Format: `AKIAIOSFODNN7EXAMPLE` (starts with "AKIA")
- Where to find: AWS Console → IAM → Users → Your User → Security Credentials → Access Keys

### 2. AWS Secret Access Key  
- Format: `wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY` (long random string)
- Where to find: Same place as Access Key ID (only shown once when created)

### 3. AWS Region
- Format: `us-east-1` (or `us-west-2`, `eu-west-1`, etc.)
- Common options: `us-east-1`, `us-west-2`, `eu-west-1`, `ap-southeast-2`
- Where to find: Top right of AWS Console, or check which region your resources are in

---

## 📋 Quick Setup Instructions

Once you provide the 3 values above, run these commands:

```bash
cd ~/Desktop/amazon-facial-rekognition

# Set the credentials
export AWS_ACCESS_KEY_ID="YOUR_ACCESS_KEY_ID_HERE"
export AWS_SECRET_ACCESS_KEY="YOUR_SECRET_ACCESS_KEY_HERE"
export AWS_REGION="us-east-1"  # or your preferred region

# Test the connection
source venv/bin/activate
python test_aws_connection.py

# If test passes, restart the server
kill $(cat server.pid) 2>/dev/null
nohup python app.py > server.log 2>&1 & echo $! > server.pid
```

---

## 🔐 How to Get AWS Credentials (If You Don't Have Them)

### Step 1: Log into AWS Console
Go to: https://console.aws.amazon.com

### Step 2: Create IAM User (if needed)
1. Search for "IAM" in the top search bar
2. Click "Users" in the left menu
3. Click "Add users" or "Create user"
4. Username: `rekognition-user` (or any name you prefer)
5. Select: **"Access key - Programmatic access"**
6. Click "Next"

### Step 3: Set Permissions
1. Click "Attach policies directly"
2. Search for: **`AmazonRekognitionFullAccess`**
3. Check the box next to it
4. Click "Next" → "Create user"

### Step 4: Save Credentials
1. **IMPORTANT:** Copy the **Access Key ID** immediately
2. Click "Show" next to Secret Access Key and copy it
3. **Save these somewhere safe** - you won't see the secret key again!

### Step 5: Note Your Region
- Look at the top right of AWS Console
- Note which region you're in (e.g., "N. Virginia" = `us-east-1`)

---

## ✅ What I'll Do With This Information

Once you provide the 3 values, I will:
1. ✅ Configure the AWS credentials in the system
2. ✅ Test the connection to Amazon Rekognition
3. ✅ Create the face recognition collection (if needed)
4. ✅ Restart the server with full functionality
5. ✅ Verify face detection and recognition is working

---

## 📝 Example Format to Provide

Please provide in this exact format:

```
AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE
AWS_SECRET_ACCESS_KEY=wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY
AWS_REGION=us-east-1
```

Or just tell me:
- Access Key ID: `AKIA...`
- Secret Access Key: `wJalr...`
- Region: `us-east-1`

---

## ⚠️ Security Note

- Never share these credentials publicly
- Never commit them to git (they're already in .gitignore)
- You can rotate/delete them anytime from AWS Console
- Consider using IAM roles in production (instead of access keys)

---

## 🎯 Current Status

- ✅ RTSP Camera: Connected
- ✅ Server: Running on http://localhost:5001
- ⏳ AWS Credentials: Waiting for you to provide
- ⏳ Face Recognition: Will work once AWS is configured


