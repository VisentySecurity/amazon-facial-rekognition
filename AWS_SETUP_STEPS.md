# AWS Setup Steps - Based on Your Screenshot

## ✅ What I See in Your Screenshot

From your AWS console screenshot, I can see:
- **User:** Matt_Wulff
- **Region:** us-east-1 (from the URL)
- **Status:** "Access key 1: Create access key" - This means you haven't created the keys yet!

## 📋 Step-by-Step Instructions

### Step 1: Create Access Keys

1. **In the AWS Console** (where you took the screenshot):
   - Look for the blue link that says **"Create access key"** under "Access key 1"
   - Click on it

2. **Select Use Case:**
   - Choose **"Application running outside AWS"** or **"Command Line Interface (CLI)"**
   - Click **"Next"**

3. **Optional: Add Description:**
   - You can add: "Amazon Rekognition Facial Recognition"
   - Click **"Next"**

4. **IMPORTANT - Copy Your Keys:**
   - You'll see:
     - **Access key ID:** Something like `AKIAIOSFODNN7EXAMPLE`
     - **Secret access key:** A long string (click "Show" to reveal it)
   - **⚠️ COPY BOTH IMMEDIATELY** - You won't see the secret key again!
   - Click **"Done"**

### Step 2: Set Permissions (If Needed)

Your user needs Rekognition permissions. Check if you have:
- Go to the **"Permissions"** tab
- Look for a policy like `AmazonRekognitionFullAccess`
- If you don't have it, you'll need to attach it:
  - Click **"Add permissions"** → **"Attach policies directly"**
  - Search for: `AmazonRekognitionFullAccess`
  - Check the box and click **"Add permissions"**

### Step 3: Provide Me the Credentials

Once you have the keys, provide them in this format:

```
AWS_ACCESS_KEY_ID=AKIA... (your actual key)
AWS_SECRET_ACCESS_KEY=wJalr... (your actual secret)
AWS_REGION=us-east-1
```

## 🔧 What I'll Do Next

Once you provide the credentials, I will:
1. Configure them in the system
2. Test the AWS Rekognition connection
3. Fix the RTSP camera connection issue
4. Get everything working!

## 📹 About the Camera Feed Issue

I'm also working on fixing the RTSP connection timeout. The camera stream might need:
- Better network connectivity
- Different RTSP settings
- Or the camera might need to be restarted

Let me know once you have the AWS credentials and I'll get everything configured!


