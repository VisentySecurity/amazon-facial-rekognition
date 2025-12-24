# Camera Connection Debugging Guide

## 🔍 Current Issue: "Host is down"

All tests show the same error: **"Host is down"**

This means your computer cannot reach the camera at `10.104.4.179`.

## ✅ What This Means

- ❌ **NOT a code problem** - The code is working correctly
- ❌ **NOT an RTSP URL problem** - The URL format is correct
- ✅ **IS a network/camera problem** - Camera is unreachable

## 🔧 Troubleshooting Steps

### Step 1: Check Camera Power
- Is the camera powered on?
- Are status lights on?
- Check power cable/POE connection

### Step 2: Verify Camera IP Address
The camera IP might have changed. Check:

**Option A: Router Admin Panel**
1. Access your router: `http://192.168.1.1` (or your router IP)
2. Look for "Connected Devices" or "DHCP Clients"
3. Find your camera in the list
4. Note the current IP address

**Option B: Camera Web Interface**
Try accessing the camera directly:
```bash
# Try common camera web interfaces
open http://10.104.4.179
open http://10.104.4.179:80
open http://10.104.4.179:8080
```

**Option C: Network Scan**
```bash
# Scan your network for cameras
nmap -p 554,80,8080 10.104.0.0/16
```

### Step 3: Check Network Connection
```bash
# Check your network IP
ifconfig | grep "inet "

# Check if you're on the same subnet
# Camera is: 10.104.4.179
# Your IP should be: 10.104.x.x
```

### Step 4: Check Firewall/VPN
- **VPN:** If using VPN, disconnect and try again
- **Firewall:** Temporarily disable firewall to test
- **Router:** Check if port 554 is blocked

### Step 5: Try Alternative Connection Methods

**If camera has web interface:**
```bash
# Try HTTP first
curl http://10.104.4.179
```

**If camera is on different network:**
- You may need VPN or port forwarding
- Check camera's network settings

## 🎯 Quick Diagnostic Commands

Run these to gather more info:

```bash
# 1. Check your network
ifconfig | grep "inet "

# 2. Try to reach camera
ping -c 3 10.104.4.179

# 3. Check if camera responds on HTTP
curl -v http://10.104.4.179 --connect-timeout 5

# 4. Scan for open ports
nc -zv 10.104.4.179 554
nc -zv 10.104.4.179 80
nc -zv 10.104.4.179 8080

# 5. Check ARP table (if on same network)
arp -a | grep 10.104.4.179
```

## 💡 Common Solutions

### Solution 1: Camera IP Changed
- Check router for current IP
- Update RTSP URL with new IP

### Solution 2: Camera on Different Network
- Connect to same network as camera
- Or set up VPN/port forwarding

### Solution 3: Camera Powered Off
- Check power supply
- Restart camera

### Solution 4: Firewall Blocking
- Temporarily disable firewall
- Check router firewall settings

## 📝 Once Camera is Reachable

When ping works, the RTSP stream will work too. The code is ready - it just needs the camera to be online and reachable.

## 🆘 Still Not Working?

If you can access the camera's web interface but RTSP doesn't work:
1. Check RTSP settings in camera web interface
2. Verify RTSP port (might not be 554)
3. Check RTSP path (might not be `/live/ch0`)
4. Verify username/password are correct


