# RTSP Camera Connection Troubleshooting

## 🔍 Current Issue

The RTSP camera at `10.104.4.179:554` is showing "Host is down" error.

## ✅ What I've Improved

1. **Multiple Connection Methods:**
   - Primary: OpenCV FFmpeg backend
   - Fallback: ffmpeg pipe (more reliable for RTSP)
   - Better timeout handling (15 seconds)

2. **Better Error Handling:**
   - Automatic reconnection attempts
   - Clear error messages
   - Multiple retry strategies

## 🔧 Troubleshooting Steps

### Step 1: Verify Camera is Accessible

```bash
# Test network connectivity
ping 10.104.4.179

# Test RTSP port
nc -zv 10.104.4.179 554
```

### Step 2: Test RTSP Stream Directly

**Option A: Using VLC**
1. Open VLC Player
2. Media → Open Network Stream
3. Enter: `rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0`
4. Click Play

**Option B: Using ffmpeg**
```bash
ffmpeg -rtsp_transport tcp -i rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0 -f image2 -vframes 1 test.jpg
```

**Option C: Using curl**
```bash
curl -v rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0
```

### Step 3: Check RTSP URL Format

Different cameras use different paths. Try these variations:

```
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/stream1
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/h264
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live
```

### Step 4: Check Network/Firewall

- **Same Network?** Ensure your computer and camera are on the same network
- **Firewall:** Port 554 (RTSP) might be blocked
- **Router:** Check if port forwarding is needed
- **VPN:** If using VPN, try disconnecting it

### Step 5: Check Camera Settings

1. **Access camera web interface:** `http://10.104.4.179`
2. Check RTSP settings:
   - RTSP port (usually 554)
   - RTSP path/stream name
   - Authentication enabled
   - RTSP protocol (TCP vs UDP)

### Step 6: Try Different Transport

The code now tries TCP transport first (more reliable). If that doesn't work, you might need UDP:

Edit `rtsp_camera.py` and change:
```python
'-rtsp_transport', 'tcp',  # Change to 'udp' if TCP doesn't work
```

## 🆘 If Still Not Working

1. **Check camera logs** for connection attempts
2. **Verify credentials** are correct
3. **Try accessing camera web interface** to confirm it's online
4. **Check if camera requires specific RTSP client** (some cameras are picky)

## 📝 Once Working

The server will automatically:
- Connect to RTSP stream
- Display video feed
- Detect faces locally
- Recognize faces with AWS API
- Track people with IDs

## ✅ Person IDs Now Always Shown

- **New faces:** "Person 0", "Person 1", etc.
- **Recognized faces:** "John (ID: 0) [85%]"
- **Tracking:** "John (ID: 0) [tracking]" when face turns away

All persons now have unique IDs that persist across frames!


