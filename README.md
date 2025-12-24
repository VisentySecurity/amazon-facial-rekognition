# Amazon Facial Recognition

A real-time face detection and recognition system that connects to RTSP cameras and uses Amazon Rekognition to identify and track people.

## Features

- 📹 **RTSP Camera Support**: Connect to any RTSP camera stream
- 👤 **Face Detection**: Real-time face detection using Amazon Rekognition
- 🏷️ **Name Assignment**: Assign and change names for detected faces
- 🔄 **Face Recognition**: Automatically recognizes previously registered faces
- 💾 **Persistent Storage**: SQLite database stores all face information
- 🌐 **Web Interface**: Modern, responsive web UI for managing faces

## Prerequisites

- Python 3.8 or higher
- AWS Account with Rekognition access
- RTSP camera or RTSP stream URL
- AWS credentials (Access Key ID and Secret Access Key)

## Installation

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Configure AWS credentials:**

You can set AWS credentials in one of these ways:

**Option 1: Environment variables (Recommended)**
```bash
export AWS_ACCESS_KEY_ID=your_access_key_id
export AWS_SECRET_ACCESS_KEY=your_secret_access_key
export AWS_REGION=us-east-1
```

**Option 2: AWS credentials file**
Create `~/.aws/credentials`:
```ini
[default]
aws_access_key_id = your_access_key_id
aws_secret_access_key = your_secret_access_key
region = us-east-1
```

3. **Configure RTSP URL:**

Edit `config.py` or set environment variable:
```bash
export RTSP_URL=rtsp://username:password@ip_address:port/stream
```

Example RTSP URLs:
- `rtsp://admin:password@192.168.1.100:554/stream1`
- `rtsp://user:pass@camera.example.com:8554/live`

## Usage

1. **Start the application:**
```bash
python app.py
```

2. **Open your browser:**
Navigate to `http://localhost:5000`

3. **Assign names to faces:**
   - When a face is detected, click "Assign Name" button
   - Enter a name for the person
   - The system will remember this person for future recognition

4. **Change names:**
   - Click "Change Name" on any recognized face
   - Update the name as needed

## How It Works

1. **Face Detection**: The system continuously reads frames from the RTSP stream and uses Amazon Rekognition to detect faces.

2. **Face Recognition**: Detected faces are compared against a collection in Amazon Rekognition to see if they match any previously registered faces.

3. **Face Registration**: When you assign a name to an unknown face, the system:
   - Extracts the face region from the frame
   - Indexes it in Amazon Rekognition collection
   - Stores the face ID and name in the local SQLite database

4. **Recognition**: When a registered person appears again, the system matches their face and displays their assigned name.

## Configuration

Edit `config.py` to customize:

- `RTSP_URL`: Your RTSP camera stream URL
- `AWS_REGION`: AWS region for Rekognition
- `REKOGNITION_COLLECTION_ID`: Collection ID for storing faces
- `DATABASE_PATH`: Path to SQLite database file

## Troubleshooting

**Camera not connecting:**
- Verify your RTSP URL is correct
- Check network connectivity to the camera
- Ensure camera credentials are correct

**AWS errors:**
- Verify AWS credentials are set correctly
- Check that your AWS account has Rekognition permissions
- Ensure you're using the correct AWS region

**No faces detected:**
- Check camera lighting conditions
- Ensure faces are clearly visible in frame
- Verify camera stream is working

## Project Structure

```
amazon-facial-rekognition/
├── app.py                 # Flask web application
├── config.py             # Configuration settings
├── database.py           # SQLite database operations
├── face_processor.py    # Face detection and recognition logic
├── rekognition_service.py # Amazon Rekognition API wrapper
├── rtsp_camera.py        # RTSP camera connection handler
├── requirements.txt      # Python dependencies
├── templates/           # HTML templates
│   └── index.html
├── static/             # Static files
│   ├── css/
│   │   └── style.css
│   └── js/
│       └── app.js
└── face_database.db    # SQLite database (created automatically)
```

## License

This project is provided as-is for educational and personal use.


