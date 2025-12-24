# RTSP Stream Testing Commands

## Quick Test Commands

### Test 1: Network Connectivity
```bash
ping -c 3 10.104.4.179
```

### Test 2: Port Connectivity
```bash
nc -zv 10.104.4.179 554
```

### Test 3: RTSP with ffmpeg (Capture Frame)
```bash
ffmpeg -rtsp_transport tcp -i rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0 -vframes 1 -f image2 test.jpg
```

### Test 4: RTSP with ffmpeg (Stream Info)
```bash
ffprobe rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0
```

### Test 5: RTSP with OpenCV Python
```python
import cv2
cap = cv2.VideoCapture('rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0', cv2.CAP_FFMPEG)
cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
if cap.isOpened():
    ret, frame = cap.read()
    if ret:
        print(f"Success! Frame: {frame.shape}")
    else:
        print("Opened but cannot read")
else:
    print("Cannot open")
cap.release()
```

### Test 6: RTSP with curl (Basic Test)
```bash
curl -v rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0
```

### Test 7: RTSP with VLC (Command Line)
```bash
vlc rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0
```

## Alternative RTSP Paths to Try

If the default path doesn't work, try these:

```bash
# Try different paths
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/stream1
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/h264
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/cam/realmonitor?channel=1&subtype=0
```

## Debugging Steps

1. **Check Network:**
   ```bash
   ping 10.104.4.179
   ```

2. **Check Port:**
   ```bash
   nc -zv 10.104.4.179 554
   ```

3. **Test with ffmpeg:**
   ```bash
   ffmpeg -rtsp_transport tcp -i rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0 -vframes 1 test.jpg
   ```

4. **Check Camera Web Interface:**
   ```bash
   open http://10.104.4.179
   ```

5. **Try UDP instead of TCP:**
   ```bash
   ffmpeg -rtsp_transport udp -i rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0 -vframes 1 test.jpg
   ```

## Common Issues

- **"Host is down"**: Camera offline or wrong IP
- **"Connection refused"**: Port blocked or camera RTSP service not running
- **"Authentication failed"**: Wrong username/password
- **"404 Not Found"**: Wrong RTSP path
- **"Timeout"**: Network latency or firewall blocking

## Full Test Script

Run the comprehensive test:
```bash
cd ~/Desktop/amazon-facial-rekognition
./test_rtsp.sh
```

This will test all connection methods and provide detailed diagnostics.


