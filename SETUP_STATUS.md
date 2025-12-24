# Setup Status & Next Steps

## ✅ What's Been Fixed

1. **Improved Error Handling**: Server now starts even if camera isn't connected
2. **Better AWS Credential Support**: Multiple ways to configure credentials
3. **Test Script**: `test_aws_connection.py` to verify AWS setup
4. **Startup Script**: `start.sh` to easily launch the server
5. **Placeholder Frame**: Shows message when camera isn't connected

## 🔧 What You Need to Do

### 1. Install Dependencies

```bash
cd ~/Desktop/amazon-facial-rekognition
./setup.sh
```

### 2. Get AWS Credentials

You need AWS credentials with Rekognition access. Two options:

**Option A: Create New IAM User** (Recommended)
1. Go to https://console.aws.amazon.com
2. Search for "IAM" → Users → Add users
3. Create user with "Programmatic access"
4. Attach policy: `AmazonRekognitionFullAccess`
5. Copy Access Key ID and Secret Access Key

**Option B: Use Existing Credentials**
If you already have AWS credentials, use those.

### 3. Configure AWS Credentials

Run the setup script:
```bash
./setup_aws.sh
```

Or set manually:
```bash
export AWS_ACCESS_KEY_ID=your_key_here
export AWS_SECRET_ACCESS_KEY=your_secret_here
export AWS_REGION=us-east-1
```

### 4. Test AWS Connection

```bash
source venv/bin/activate
python test_aws_connection.py
```

You should see: `✅ AWS Rekognition connection test PASSED!`

### 5. Configure RTSP Camera (Optional)

```bash
export RTSP_URL='rtsp://username:password@ip_address:port/stream'
```

Or edit `config.py` and set the RTSP_URL.

### 6. Start the Server

```bash
./start.sh
```

Or:
```bash
source venv/bin/activate
python app.py
```

Then open: **http://localhost:5000**

## 📋 Files Created

- `test_aws_connection.py` - Test AWS credentials
- `setup_aws.sh` - Interactive AWS setup
- `start.sh` - Easy server startup
- `AWS_SETUP.md` - Detailed AWS setup guide
- `QUICK_SETUP.md` - Quick reference

## 🐛 Common Issues

**"No module named 'boto3'"**
→ Run `./setup.sh` to install dependencies

**"Invalid credentials"**
→ Check your AWS Access Key ID and Secret Access Key

**"Access Denied"**
→ Your IAM user needs `AmazonRekognitionFullAccess` policy

**"Camera not connecting"**
→ Server will still start. Check RTSP URL format and network connectivity

## 📞 Need Help?

See the detailed guides:
- `AWS_SETUP.md` - Complete AWS setup instructions
- `README.md` - Full documentation
- `QUICK_SETUP.md` - Quick reference


