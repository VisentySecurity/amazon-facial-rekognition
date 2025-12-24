import cv2
import numpy as np
from typing import Optional, Tuple
import time
import subprocess
import os

class RTSPCamera:
    def __init__(self, rtsp_url: str = None, use_webcam: bool = False, webcam_index: int = 0):
        self.rtsp_url = rtsp_url
        self.use_webcam = use_webcam
        self.webcam_index = webcam_index
        self.cap: Optional[cv2.VideoCapture] = None
        self.is_connected = False
        self.use_ffmpeg_pipe = False
        self.ffmpeg_process = None
    
    def connect(self) -> bool:
        """Connect to RTSP stream or webcam"""
        try:
            # Use webcam if requested
            if self.use_webcam:
                print(f"🔌 Attempting to connect to webcam (index {self.webcam_index})...")
                self.cap = cv2.VideoCapture(self.webcam_index)
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                self.cap.set(cv2.CAP_PROP_FPS, 30)
                
                if self.cap.isOpened():
                    ret, frame = self.cap.read()
                    if ret and frame is not None:
                        self.is_connected = True
                        print(f"✅ Successfully connected to webcam")
                        print(f"   Resolution: {int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}")
                        return True
                    else:
                        print(f"⚠️  Webcam opened but cannot read frames")
                        self.cap.release()
                        self.cap = None
                else:
                    print(f"❌ Cannot open webcam (index {self.webcam_index})")
                    print(f"   Try a different index (0, 1, 2, etc.)")
                return False
            
            # RTSP connection
            if not self.rtsp_url:
                print("❌ No RTSP URL provided")
                return False
                
            print(f"🔌 Attempting to connect to RTSP stream...")
            print(f"   URL: {self.rtsp_url.split('@')[1] if '@' in self.rtsp_url else 'hidden'}")
            
            # Try multiple connection methods
            # Method 1: Direct FFmpeg
            self.cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_FFMPEG)
            
            # Configure RTSP settings
            self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # Reduce latency
            self.cap.set(cv2.CAP_PROP_FPS, 30)
            
            # Set timeout
            self.cap.set(cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 15000)  # 15 second timeout
            self.cap.set(cv2.CAP_PROP_READ_TIMEOUT_MSEC, 10000)  # 10 second read timeout
            
            if self.cap.isOpened():
                print("   Stream opened, testing frame read...")
                # Try reading a few frames to ensure connection is stable
                frames_read = 0
                for i in range(3):
                    ret, frame = self.cap.read()
                    if ret and frame is not None and frame.size > 0:
                        frames_read += 1
                    else:
                        break
                    time.sleep(0.1)
                
                if frames_read > 0:
                    self.is_connected = True
                    print(f"✅ Successfully connected to RTSP stream ({frames_read} test frames read)")
                    return True
                else:
                    print(f"⚠️  RTSP stream opened but cannot read frames")
                    self.cap.release()
                    self.cap = None
            else:
                print(f"❌ Cannot open RTSP stream")
            
            # Method 2: Try with ffmpeg pipe as fallback
            print("   Trying ffmpeg pipe method...")
            try:
                # Use ffmpeg to pipe RTSP stream
                ffmpeg_cmd = [
                    'ffmpeg',
                    '-rtsp_transport', 'tcp',  # Use TCP instead of UDP for reliability
                    '-i', self.rtsp_url,
                    '-f', 'rawvideo',
                    '-pix_fmt', 'bgr24',
                    '-an',  # No audio
                    '-'
                ]
                
                self.ffmpeg_process = subprocess.Popen(
                    ffmpeg_cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    bufsize=10**8
                )
                
                # Test if ffmpeg is working by reading a small amount
                time.sleep(2)  # Give ffmpeg time to connect
                
                if self.ffmpeg_process.poll() is None:  # Process is still running
                    self.use_ffmpeg_pipe = True
                    self.is_connected = True
                    print(f"✅ Connected using ffmpeg pipe")
                    return True
                else:
                    # Process died, read error
                    stderr = self.ffmpeg_process.stderr.read().decode()
                    print(f"   ffmpeg error: {stderr[:200]}")
                    self.ffmpeg_process = None
            except FileNotFoundError:
                print("   ffmpeg not found, skipping pipe method")
            except Exception as e:
                print(f"   ffmpeg pipe error: {e}")
                if self.ffmpeg_process:
                    try:
                        self.ffmpeg_process.terminate()
                    except:
                        pass
                    self.ffmpeg_process = None
            
            return False
        except Exception as e:
            print(f"❌ Error connecting to RTSP stream: {e}")
            return False
    
    def read_frame(self) -> Optional[np.ndarray]:
        """Read a frame from the RTSP stream"""
        if not self.is_connected:
            # Try to reconnect
            if self.connect():
                return self.read_frame()
            return None
        
        # Handle ffmpeg pipe method
        if self.use_ffmpeg_pipe and self.ffmpeg_process:
            try:
                # Read frame from ffmpeg pipe
                # Assuming 1920x1080 resolution (adjust if needed)
                width, height = 1920, 1080
                frame_size = width * height * 3
                
                raw_frame = self.ffmpeg_process.stdout.read(frame_size)
                if len(raw_frame) != frame_size:
                    # Incomplete frame or stream ended
                    if self.ffmpeg_process.poll() is not None:
                        # Process died, reconnect
                        self.is_connected = False
                        self.ffmpeg_process = None
                        return None
                    return None
                
                frame = np.frombuffer(raw_frame, dtype=np.uint8)
                frame = frame.reshape((height, width, 3))
                return frame
            except Exception as e:
                print(f"⚠️  Error reading from ffmpeg pipe: {e}")
                self.is_connected = False
                if self.ffmpeg_process:
                    try:
                        self.ffmpeg_process.terminate()
                    except:
                        pass
                    self.ffmpeg_process = None
                return None
        
        # Handle OpenCV method
        if not self.cap:
            return None
        
        try:
            # RTSP buffering fix:
            # OpenCV/FFmpeg may buffer frames; if our processing is slower than the stream,
            # we fall behind and then "speed up". We aggressively drop buffered frames
            # and retrieve the most recent one.
            if not self.use_webcam:
                # Grab a few frames without decoding to flush buffer
                for _ in range(3):
                    try:
                        self.cap.grab()
                    except Exception:
                        break
                ret, frame = self.cap.retrieve()
            else:
                ret, frame = self.cap.read()
            if ret and frame is not None and frame.size > 0:
                return frame
            else:
                # Frame read failed - try to reconnect
                print("⚠️  Frame read failed, attempting reconnection...")
                self.is_connected = False
                if self.cap:
                    self.cap.release()
                    self.cap = None
                time.sleep(1)
                if self.connect():
                    return self.read_frame()
                return None
        except Exception as e:
            print(f"⚠️  Error reading frame: {e}")
            self.is_connected = False
            # Try to reconnect
            if self.cap:
                try:
                    self.cap.release()
                except:
                    pass
                self.cap = None
            time.sleep(1)
            if self.connect():
                return self.read_frame()
            return None
    
    def release(self):
        """Release the camera connection"""
        if self.ffmpeg_process:
            try:
                self.ffmpeg_process.terminate()
                self.ffmpeg_process.wait(timeout=2)
            except:
                try:
                    self.ffmpeg_process.kill()
                except:
                    pass
            self.ffmpeg_process = None
        
        if self.cap:
            self.cap.release()
            self.cap = None
        
        self.is_connected = False
        self.use_ffmpeg_pipe = False

