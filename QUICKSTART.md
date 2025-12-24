# Quick Start Guide

## 1. Install Dependencies

Run the setup script:
```bash
cd ~/Desktop/amazon-facial-rekognition
./setup.sh
```

Or manually:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## 2. Configure RTSP Camera

Edit `config.py` and set your RTSP URL:
```python
RTSP_URL = 'rtsp://username:password@ip_address:port/stream'
```

Or set as environment variable:
```bash
export RTSP_URL='rtsp://admin:password@192.168.1.100:554/stream1'
```

## 3. Configure AWS Credentials

Set your AWS credentials (choose one method):

**Method 1: Environment Variables**
```bash
export AWS_ACCESS_KEY_ID=your_access_key_id
export AWS_SECRET_ACCESS_KEY=your_secret_access_key
export AWS_REGION=us-east-1
```

**Method 2: AWS CLI**
```bash
aws configure
```

## 4. Run the Application

```bash
source venv/bin/activate
python app.py
```

## 5. Open in Browser

Navigate to: `http://localhost:5000`

## Usage Tips

- **Assign Names**: Click "Assign Name" on any detected face to register them
- **Change Names**: Click "Change Name" on recognized faces to update their name
- **Automatic Recognition**: Once registered, faces are automatically recognized when they appear again
- **View Registered**: Check the "Registered Faces" panel to see all known people

## Troubleshooting

**Camera not connecting?**
- Check RTSP URL format: `rtsp://user:pass@ip:port/path`
- Verify camera is accessible on your network
- Test RTSP URL with VLC player first

**AWS errors?**
- Verify credentials are correct
- Check AWS Rekognition permissions
- Ensure you're in the correct AWS region

**No faces detected?**
- Ensure good lighting
- Faces should be clearly visible
- Check camera stream quality


