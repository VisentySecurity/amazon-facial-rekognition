# Server Status

## ✅ Server is Running!

**URL:** http://localhost:5001

**Status:** Active and responding

## Current Configuration

- **Port:** 5001 (changed from 5000 due to macOS AirPlay conflict)
- **RTSP Camera:** Not connected (using placeholder)
- **AWS Rekognition:** Credentials not configured

## What's Working

✅ Web interface is accessible
✅ API endpoints are responding
✅ Server is running in background
✅ Face detection UI is ready

## What Needs Configuration

⚠️ **AWS Credentials:** Not set up yet
   - Run: `./setup_aws.sh` or set environment variables
   - Then test: `python test_aws_connection.py`

⚠️ **RTSP Camera:** Not connected
   - Set RTSP_URL environment variable or edit config.py
   - Format: `rtsp://username:password@ip_address:port/stream`

## Server Management

**View logs:**
```bash
tail -f ~/Desktop/amazon-facial-rekognition/server.log
```

**Stop server:**
```bash
kill $(cat ~/Desktop/amazon-facial-rekognition/server.pid)
```

**Restart server:**
```bash
cd ~/Desktop/amazon-facial-rekognition
kill $(cat server.pid) 2>/dev/null
source venv/bin/activate
nohup python app.py > server.log 2>&1 & echo $! > server.pid
```

## Next Steps

1. **Configure AWS credentials** to enable face recognition
2. **Set RTSP camera URL** to connect your camera
3. **Open http://localhost:5001** in your browser

The server will continue running in the background!


