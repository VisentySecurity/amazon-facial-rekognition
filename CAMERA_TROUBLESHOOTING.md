# Camera Feed Troubleshooting

## 🔍 Current Issue

The RTSP camera at `10.104.4.179:554` is not reachable. Error: "Host is down"

## ✅ What's Working

- ✅ Server is running
- ✅ AWS Rekognition is configured
- ✅ Rate limiting is implemented
- ✅ Web interface is accessible

## 🔧 How to Fix Camera Connection

### Step 1: Verify Camera is Online

1. **Check Camera Power:**
   - Is the camera powered on?
   - Are status lights on?

2. **Test Network Connectivity:**
   ```bash
   ping 10.104.4.179
   ```
   - If ping fails, camera is offline or unreachable
   - If ping works, network is OK

### Step 2: Test RTSP Stream in VLC

1. **Open VLC Player**
2. **Media → Open Network Stream**
3. **Enter URL:**
   ```
   rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0
   ```
4. **Click Play**

**Results:**
- ✅ **If VLC works:** Stream is fine, it's a code issue (we'll fix it)
- ❌ **If VLC doesn't work:** Camera/network issue (check camera settings)

### Step 3: Check Camera Settings

If VLC doesn't work, check:

1. **RTSP Port:** Should be 554 (default)
2. **RTSP Path:** Might be `/live/ch0` or `/stream1` or `/h264`
3. **Username/Password:** Verify credentials are correct
4. **Camera IP:** Confirm IP address hasn't changed

### Step 4: Alternative RTSP Paths to Try

Different cameras use different paths. Try these:

```
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/stream1
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/h264
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/
rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live
```

### Step 5: Check Firewall/Router

- Port 554 (RTSP) might be blocked
- Check router firewall settings
- Ensure port forwarding is set up if needed

## 🔄 Once Camera is Working

The server will automatically:
1. Connect to the RTSP stream
2. Display video feed in the web interface
3. Detect faces (rate limited to 5 TPS)
4. Recognize faces (rate limited to 15 TPS)
5. Allow you to assign names to detected faces

## 📝 Update RTSP URL

If you find the correct RTSP path, update it:

**Option 1: Edit config.py**
```python
RTSP_URL = 'rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/correct/path'
```

**Option 2: Environment Variable**
```bash
export RTSP_URL='rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/correct/path'
```

Then restart the server.

## 🆘 Still Not Working?

1. **Check camera documentation** for correct RTSP URL format
2. **Try accessing camera web interface** (usually http://10.104.4.179)
3. **Check camera logs** for connection attempts
4. **Verify network:** Ensure your computer and camera are on the same network

The server will keep trying to reconnect automatically every 2 seconds when the camera is offline.


