# Quick Setup Guide

## 🚀 Get Started in 3 Steps

### Step 1: Install Dependencies

```bash
cd ~/Desktop/amazon-facial-rekognition
./setup.sh
```

This will:
- Create a Python virtual environment
- Install all required packages

### Step 2: Configure AWS Credentials

**Option A: Quick Setup Script**
```bash
./setup_aws.sh
```

**Option B: Manual Setup**
```bash
export AWS_ACCESS_KEY_ID=your_access_key_id
export AWS_SECRET_ACCESS_KEY=your_secret_access_key
export AWS_REGION=us-east-1
```

**Need AWS credentials?** See `AWS_SETUP.md` for detailed instructions.

### Step 3: Test & Start

**Test AWS Connection:**
```bash
source venv/bin/activate
python test_aws_connection.py
```

**Start the Server:**
```bash
./start.sh
```

Or manually:
```bash
source venv/bin/activate
python app.py
```

Then open: **http://localhost:5000**

## 📹 Configure RTSP Camera (Optional)

The server will start even without a camera. To add your camera:

```bash
export RTSP_URL='rtsp://username:password@ip_address:port/stream'
```

Or edit `config.py`:
```python
RTSP_URL = 'rtsp://username:password@ip_address:port/stream'
```

## ✅ Verification Checklist

- [ ] Dependencies installed (`./setup.sh`)
- [ ] AWS credentials configured
- [ ] AWS connection test passes (`python test_aws_connection.py`)
- [ ] RTSP URL configured (if using camera)
- [ ] Server starts without errors (`./start.sh`)
- [ ] Can access http://localhost:5000

## 🆘 Need Help?

- **AWS Setup**: See `AWS_SETUP.md`
- **Full Documentation**: See `README.md`
- **Quick Reference**: See `QUICKSTART.md`


