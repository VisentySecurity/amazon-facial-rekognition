import os

# RTSP Camera Configuration
# Set RTSP_URL via environment variable
RTSP_URL = os.getenv('RTSP_URL', '')

# AWS Configuration
# IMPORTANT: Set these via environment variables for security
# Do not hardcode credentials in this file
AWS_REGION = os.getenv('AWS_REGION', 'us-east-1')
AWS_ACCESS_KEY_ID = os.getenv('AWS_ACCESS_KEY_ID', '')
AWS_SECRET_ACCESS_KEY = os.getenv('AWS_SECRET_ACCESS_KEY', '')

# Amazon Rekognition Configuration
REKOGNITION_COLLECTION_ID = os.getenv('REKOGNITION_COLLECTION_ID', 'face-recognition-collection')

# Application Configuration
DATABASE_PATH = 'face_database.db'
UPLOAD_FOLDER = 'uploads'
MAX_FACES_PER_FRAME = 10

# API Rate Limiting Configuration
# Amazon Rekognition Limits:
# - Face Detection: 5 TPS (transactions per second)
# - Face Search/Recognition: 20 TPS
# We process frames at ~30 FPS, so we need to skip frames to stay within limits
FRAMES_TO_SKIP_BEFORE_DETECTION = 6  # Process every 6th frame = ~5 FPS for detection
FRAMES_TO_SKIP_BEFORE_RECOGNITION = 2  # Process every 2nd frame = ~15 FPS for recognition

# Video Processing Throttle
# This limits how often we run the heavy pipeline (YOLO + tracking + face logic).
# Useful for RTSP streams to prevent buffering/latency build-up.
# Increased to 15 FPS for better multi-person tracking (was 10)
PROCESS_FPS = int(os.getenv('PROCESS_FPS', '15'))
