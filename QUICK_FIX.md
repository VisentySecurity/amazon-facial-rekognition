# Quick Fix: Camera Not Found

## 🔍 What We Found

- ✅ You're on the right network: `10.104.8.101`
- ❌ Camera at `10.104.4.179` is not responding
- ⚠️ ARP shows "(incomplete)" - camera was seen but can't connect

## 🎯 Most Likely Issues

### 1. Camera IP Changed
The camera might have a new IP address. Check:

**Option A: Router Admin**
- Go to your router admin page
- Look for "Connected Devices" or "DHCP Clients"
- Find your camera (look for camera brand name)
- Note the current IP

**Option B: Camera Web Interface**
Try these common camera IPs:
```bash
# Common camera IPs to try
open http://10.104.4.1
open http://10.104.4.100
open http://10.104.4.200
open http://192.168.1.108  # Common default
```

### 2. Camera is Offline
- Check if camera is powered on
- Check power cable/POE connection
- Restart the camera

### 3. Camera on Different VLAN/Network
- Some networks separate cameras on different VLANs
- You might need VPN or special network access

## 🔧 Quick Test Commands

Run these to find your camera:

```bash
# 1. Check your router's device list
# (Access router admin panel)

# 2. Try common camera IPs
for ip in 10.104.4.{1..10} 10.104.4.{100..110}; do
    echo "Testing $ip..."
    curl -s -o /dev/null -w "$ip: %{http_code}\n" --connect-timeout 1 http://$ip 2>/dev/null
done

# 3. Scan for RTSP ports
nmap -p 554 10.104.4.0/24
```

## 💡 Solution

Once you find the correct camera IP:

1. **Update RTSP URL in the web UI:**
   - Go to http://localhost:5001
   - Enter new RTSP URL: `rtsp://11QgE4OL:g1Fu2uheUDptoBre@NEW_IP:554/live/ch0`
   - Click "Connect Camera"

2. **Or update config.py:**
   ```python
   RTSP_URL = 'rtsp://11QgE4OL:g1Fu2uheUDptoBre@NEW_IP:554/live/ch0'
   ```

## ✅ Once Camera is Found

The code is ready - just needs the correct IP address!


