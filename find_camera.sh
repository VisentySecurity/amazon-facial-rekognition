#!/bin/bash

echo "🔍 Camera Network Diagnostic Tool"
echo "=================================="
echo ""

# Check your network IP
echo "1. Your Network Configuration:"
echo "-------------------------------"
ifconfig | grep -A 1 "inet " | grep -v "127.0.0.1" | head -4
echo ""

# Check if camera IP is in ARP table
echo "2. Checking ARP Table for Camera:"
echo "----------------------------------"
CAMERA_IP="10.104.4.179"
arp -a | grep "$CAMERA_IP" || echo "   Camera not found in ARP table"
echo ""

# Try to ping camera
echo "3. Testing Camera Connectivity:"
echo "--------------------------------"
ping -c 2 -W 2 $CAMERA_IP 2>&1 | head -5
echo ""

# Check if camera responds on HTTP
echo "4. Testing Camera Web Interface:"
echo "---------------------------------"
echo "   Trying HTTP port 80..."
curl -s -o /dev/null -w "   HTTP Status: %{http_code}\n" --connect-timeout 3 http://$CAMERA_IP 2>&1 | grep -v "curl" || echo "   No response on port 80"
echo "   Trying HTTP port 8080..."
curl -s -o /dev/null -w "   HTTP Status: %{http_code}\n" --connect-timeout 3 http://$CAMERA_IP:8080 2>&1 | grep -v "curl" || echo "   No response on port 8080"
echo ""

# Check RTSP port
echo "5. Testing RTSP Port:"
echo "---------------------"
nc -zv -w 3 $CAMERA_IP 554 2>&1 | head -1
echo ""

# Network scan suggestion
echo "6. Network Scan Options:"
echo "------------------------"
echo "   If camera IP might have changed, try scanning your network:"
echo "   nmap -sn 10.104.0.0/16 | grep -A 1 'Nmap scan report'"
echo "   (This will show all devices on 10.104.x.x network)"
echo ""

echo "=================================="
echo "💡 Next Steps:"
echo "1. If ping fails: Camera is offline or wrong IP"
echo "2. If HTTP works but RTSP doesn't: Check RTSP settings"
echo "3. If nothing works: Camera might be on different network"
echo ""


