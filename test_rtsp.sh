#!/bin/bash

RTSP_URL="rtsp://11QgE4OL:g1Fu2uheUDptoBre@10.104.4.179:554/live/ch0"

echo "🔍 Testing RTSP Stream: $RTSP_URL"
echo "=================================="
echo ""

# Extract components
CAMERA_IP=$(echo $RTSP_URL | sed -n 's/.*@\([^:]*\):.*/\1/p')
CAMERA_PORT=$(echo $RTSP_URL | sed -n 's/.*:\([0-9]*\)\/.*/\1/p')

echo "📡 Camera IP: $CAMERA_IP"
echo "🔌 Camera Port: $CAMERA_PORT"
echo ""

# Test 1: Ping camera
echo "Test 1: Network Connectivity (Ping)"
echo "-----------------------------------"
if ping -c 3 -W 2 $CAMERA_IP > /dev/null 2>&1; then
    echo "✅ Camera is reachable via ping"
else
    echo "❌ Camera is NOT reachable via ping"
    echo "   Check: Camera power, network connection, firewall"
fi
echo ""

# Test 2: Port connectivity
echo "Test 2: Port Connectivity (nc/netcat)"
echo "--------------------------------------"
if command -v nc > /dev/null; then
    if nc -zv -w 3 $CAMERA_IP $CAMERA_PORT 2>&1 | grep -q "succeeded"; then
        echo "✅ Port $CAMERA_PORT is open and accessible"
    else
        echo "❌ Port $CAMERA_PORT is NOT accessible"
        echo "   Check: Firewall, port forwarding, camera RTSP service"
    fi
else
    echo "⚠️  netcat (nc) not installed, skipping port test"
fi
echo ""

# Test 3: RTSP with ffmpeg (if available)
echo "Test 3: RTSP Stream Test (ffmpeg)"
echo "---------------------------------"
if command -v ffmpeg > /dev/null; then
    echo "Attempting to connect and read 1 frame..."
    timeout 10 ffmpeg -rtsp_transport tcp -i "$RTSP_URL" -vframes 1 -f image2 test_frame.jpg 2>&1 | tail -10
    
    if [ -f test_frame.jpg ]; then
        echo "✅ Successfully captured frame!"
        echo "   Frame saved as: test_frame.jpg"
        rm -f test_frame.jpg
    else
        echo "❌ Failed to capture frame"
        echo "   Check: RTSP URL path, credentials, camera settings"
    fi
else
    echo "⚠️  ffmpeg not installed"
    echo "   Install with: brew install ffmpeg"
fi
echo ""

# Test 4: RTSP with OpenCV Python
echo "Test 4: RTSP Stream Test (OpenCV Python)"
echo "----------------------------------------"
python3 << EOF
import cv2
import sys

rtsp_url = "$RTSP_URL"
print(f"Connecting to: {rtsp_url.split('@')[1] if '@' in rtsp_url else 'hidden'}")

# Try different methods
methods = [
    ("FFmpeg", cv2.CAP_FFMPEG),
    ("GStreamer", cv2.CAP_GSTREAMER),
    ("Any", cv2.CAP_ANY)
]

for method_name, method_flag in methods:
    print(f"\nTrying {method_name} backend...")
    cap = cv2.VideoCapture(rtsp_url, method_flag)
    cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
    cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 10000)
    
    if cap.isOpened():
        print(f"  ✅ Stream opened with {method_name}")
        ret, frame = cap.read()
        if ret and frame is not None:
            print(f"  ✅ Frame read successfully: {frame.shape}")
            cap.release()
            sys.exit(0)
        else:
            print(f"  ⚠️  Stream opened but cannot read frames")
    else:
        print(f"  ❌ Cannot open stream with {method_name}")
    cap.release()

print("\n❌ All methods failed")
sys.exit(1)
EOF

echo ""
echo "=================================="
echo "Test Complete!"
echo ""
echo "💡 Next Steps:"
echo "1. If ping fails: Check camera power and network"
echo "2. If port test fails: Check firewall/port forwarding"
echo "3. If ffmpeg works but OpenCV doesn't: Code issue"
echo "4. If nothing works: Check RTSP URL path and credentials"


