from flask import Flask, render_template, Response, jsonify, request
import cv2
import numpy as np
import threading
import time
from rtsp_camera import RTSPCamera
from face_processor import FaceProcessor
from config import RTSP_URL, PROCESS_FPS
import os

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = 'uploads'

# Global variables
camera = None
face_processor = None
current_frame = None
current_faces = []
frame_lock = threading.Lock()
current_rtsp_url = RTSP_URL
current_camera_type = 'rtsp'  # 'rtsp' or 'webcam'
camera_lock = threading.Lock()

def init_camera(rtsp_url=None, use_webcam=False, webcam_index=0):
    """Initialize camera connection"""
    global camera, face_processor, current_rtsp_url, current_camera_type
    
    # Initialize face processor first (needs AWS connection)
    if face_processor is None:
        try:
            face_processor = FaceProcessor()
            print("✅ Face processor initialized successfully")
        except Exception as e:
            print(f"❌ Error initializing face processor: {e}")
            print("Please check your AWS credentials and Rekognition access")
            return False
    
    # Release old camera if exists
    with camera_lock:
        if camera:
            camera.release()
        
        # Initialize new camera
        if use_webcam:
            camera = RTSPCamera(use_webcam=True, webcam_index=webcam_index)
            current_camera_type = 'webcam'
        else:
            url_to_use = rtsp_url or current_rtsp_url
            camera = RTSPCamera(rtsp_url=url_to_use)
            current_rtsp_url = url_to_use
            current_camera_type = 'rtsp'
        
        if not camera.connect():
            if use_webcam:
                print(f"⚠️  Warning: Failed to connect to webcam (index {webcam_index})")
            else:
                print(f"⚠️  Warning: Failed to connect to RTSP stream: {url_to_use}")
            print("The server will start but video feed will not be available.")
            return False
        
        if use_webcam:
            print(f"✅ Webcam connected successfully (index {webcam_index})")
        else:
            print(f"✅ Camera connected successfully to: {url_to_use.split('@')[1] if '@' in url_to_use else 'hidden'}")
        return True

def camera_loop():
    """Main camera processing loop"""
    global current_frame, current_faces, camera, face_processor
    
    print("🎬 Camera loop started")
    loop_count = 0
    
    target_fps = max(1, int(PROCESS_FPS))
    frame_interval = 1.0 / float(target_fps)
    last_tick = 0.0

    while True:
        try:
            loop_count += 1
            if loop_count == 1:
                print(f"🔄 Camera loop first iteration!")
            if loop_count % 100 == 0:
                print(f"🔄 Camera loop iteration {loop_count}")
            
            if camera and camera.is_connected:
                now = time.time()
                # Throttle capture+processing to target FPS to avoid RTSP buffer buildup.
                if last_tick and (now - last_tick) < frame_interval:
                    time.sleep(max(0.0, frame_interval - (now - last_tick)))
                last_tick = time.time()

                frame = camera.read_frame()
                if frame is not None:
                    if loop_count % 100 == 0:
                        print(f"📹 Read frame {loop_count}: {frame.shape}")
                    try:
                        # Always show the raw frame, even if we're skipping API calls
                        # Process frame for face detection and recognition (with rate limiting)
                        result = face_processor.process_frame(frame)
                        
                        # Draw faces on frame (will use cached faces if API was skipped)
                        processed_frame = face_processor.draw_faces_on_frame(
                            result['frame'],
                            result['faces']
                        )
                        
                        with frame_lock:
                            current_frame = processed_frame
                            current_faces = result['faces']
                    except Exception as e:
                        print(f"⚠️  Error processing frame: {e}")
                        # Still show the raw frame even if processing fails
                        with frame_lock:
                            current_frame = frame
                            current_faces = []
                else:
                    # Camera disconnected, try to reconnect
                    time.sleep(2)
                    if camera:
                        try:
                            camera.connect()
                        except Exception as e:
                            print(f"⚠️  Error reconnecting camera: {e}")
            else:
                # Try to connect to camera
                time.sleep(2)
                if camera:
                    try:
                        camera.connect()
                    except Exception as e:
                        print(f"⚠️  Error connecting camera: {e}")
        except Exception as e:
            print(f"❌ Error in camera loop: {e}")
            import traceback
            traceback.print_exc()
            time.sleep(2)  # Wait before retrying

def generate_frames():
    """Generate video frames for streaming"""
    global current_frame
    
    # Create a placeholder frame for when camera is not connected
    placeholder = cv2.imread('static/placeholder.jpg') if os.path.exists('static/placeholder.jpg') else None
    if placeholder is None:
        # Create a simple placeholder frame
        placeholder = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(placeholder, 'Camera Not Connected', (150, 220), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        cv2.putText(placeholder, 'Please configure RTSP_URL', (100, 260), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (200, 200, 200), 2)
    
    while True:
        with frame_lock:
            frame_to_send = current_frame if current_frame is not None else placeholder
            
            if frame_to_send is not None:
                ret, buffer = cv2.imencode('.jpg', frame_to_send, [cv2.IMWRITE_JPEG_QUALITY, 85])
                if ret:
                    frame_bytes = buffer.tobytes()
                    yield (b'--frame\r\n'
                           b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
        time.sleep(0.033)  # ~30 FPS

@app.route('/')
def index():
    """Main page"""
    return render_template('index.html')

@app.route('/video_feed')
def video_feed():
    """Video streaming route"""
    return Response(
        generate_frames(),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )

@app.route('/api/faces', methods=['GET'])
def get_faces():
    """Get current detected faces"""
    with frame_lock:
        return jsonify({'faces': current_faces})

@app.route('/api/faces/<int:face_index>/name', methods=['POST'])
def update_face_name(face_index):
    """Update name for a face"""
    data = request.json
    new_name = data.get('name', '')
    
    if not new_name:
        return jsonify({'error': 'Name is required'}), 400
    
    with frame_lock:
        if face_index < len(current_faces):
            face = current_faces[face_index]
            person_id = face.get('person_id')
            
            if face['is_recognized'] and face['face_id']:
                # Update existing face
                success = face_processor.update_face_name(face['face_id'], new_name)
                if success:
                    # Update tracker cache
                    person_id = face.get('person_id')
                    if person_id is not None and person_id in face_processor.recognized_persons:
                        face_processor.recognized_persons[person_id]['name'] = new_name
                    return jsonify({'success': True, 'message': 'Name updated'})
            else:
                # Register new face
                frame_copy = current_frame.copy() if current_frame is not None else None
                if frame_copy is not None:
                    face_id = face_processor.register_face(
                        frame_copy,
                        face['bounding_box'],
                        new_name,
                        person_id=person_id
                    )
                    if face_id:
                        return jsonify({'success': True, 'message': 'Face registered', 'face_id': face_id})
        
        return jsonify({'error': 'Face not found'}), 404

@app.route('/api/registered-faces', methods=['GET'])
def get_registered_faces():
    """Get all registered faces"""
    faces = face_processor.database.get_all_faces()
    return jsonify({'faces': faces})

@app.route('/api/face-image/<face_id>', methods=['GET'])
def get_face_image(face_id):
    """Get the face image for a registered face"""
    from flask import send_file
    import os
    
    face_image_path = os.path.join('uploads/faces', f"{face_id}.jpg")
    if os.path.exists(face_image_path):
        return send_file(face_image_path, mimetype='image/jpeg')
    else:
        # Return a placeholder or 404
        return jsonify({'error': 'Face image not found'}), 404

@app.route('/api/face-quality-stats', methods=['GET'])
def get_face_quality_stats():
    """Get current face quality statistics for all pending tracks"""
    if face_processor:
        stats = []
        for track_id, pending in face_processor.pending_identification.items():
            stats.append({
                'track_id': track_id,
                'faces_collected': len(pending['faces_collected']),
                'best_quality': pending['best_quality'],
                'time_elapsed': time.time() - pending['first_seen_time'],
                'aws_ready': pending['best_quality'] >= face_processor.quality_threshold_for_aws
            })
        return jsonify({'pending_tracks': stats})
    return jsonify({'pending_tracks': []})

@app.route('/api/face-history/<face_id>', methods=['GET'])
def get_face_history(face_id):
    """Get the progression of face images used for a person over time"""
    if face_processor:
        history = face_processor.database.get_face_history(face_id)
        # add urls for frontend convenience
        for item in history:
            img_path = item.get('image_path') or ''
            filename = os.path.basename(img_path) if img_path else ''
            item['image_url'] = f"/api/face-image-file/{filename}" if filename else None
        return jsonify({'history': history})
    return jsonify({'history': []})


@app.route('/api/face-image-file/<path:filename>', methods=['GET'])
def get_face_image_file(filename):
    """
    Serve a face image file from uploads/faces by filename only (no directories).
    Used for face history gallery images.
    """
    from flask import send_file
    safe_name = os.path.basename(filename)
    face_image_path = os.path.join('uploads', 'faces', safe_name)
    if os.path.exists(face_image_path):
        return send_file(face_image_path, mimetype='image/jpeg')
    return jsonify({'error': 'Face image not found'}), 404


@app.route('/api/person/<face_id>', methods=['GET'])
def get_person_details(face_id):
    """Get full details for a registered person: base record, history, face vectors, recognition log."""
    if not face_processor:
        return jsonify({'error': 'Face processor not initialized'}), 500

    person = face_processor.database.get_face(face_id)
    if not person:
        return jsonify({'error': 'Person not found'}), 404

    history = face_processor.database.get_face_history(face_id)
    for item in history:
        img_path = item.get('image_path') or ''
        filename = os.path.basename(img_path) if img_path else ''
        item['image_url'] = f"/api/face-image-file/{filename}" if filename else None

    vectors = face_processor.database.get_face_vectors(face_id)
    for v in vectors:
        img_path = v.get('image_path') or ''
        filename = os.path.basename(img_path) if img_path else ''
        v['image_url'] = f"/api/face-image-file/{filename}" if filename else None

    recents = face_processor.database.get_recognition_log(face_id, limit=50)

    # convenience url for primary thumbnail
    person['thumbnail_url'] = f"/api/face-image/{face_id}" if person.get('face_image_path') else None

    return jsonify(
        {
            'person': person,
            'history': history,
            'aws_face_vectors': vectors,
            'recognition_log': recents,
        }
    )

@app.route('/api/registered-faces/<face_id>', methods=['DELETE'])
def delete_registered_face(face_id):
    """Delete a registered face"""
    try:
        # Delete from database
        if face_processor.database.delete_face(face_id):
            # Also try to delete from AWS Rekognition
            try:
                face_processor.rekognition.delete_face(face_id)
            except Exception as e:
                print(f"Warning: Could not delete face from AWS: {e}")
            return jsonify({'success': True, 'message': 'Face deleted'})
        else:
            return jsonify({'error': 'Face not found'}), 404
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/registered-faces/<face_id>/name', methods=['PUT'])
def update_registered_face_name(face_id):
    """Update the name for a registered face"""
    data = request.json
    new_name = data.get('name', '').strip()
    
    if not new_name:
        return jsonify({'error': 'Name is required'}), 400
    
    if face_processor.database.update_face_name(face_id, new_name):
        # Also update in the identified_persons cache
        for person_id, info in face_processor.identified_persons.items():
            if info.get('face_id') == face_id:
                info['name'] = new_name
        return jsonify({'success': True, 'message': 'Name updated'})
    else:
        return jsonify({'error': 'Face not found'}), 404

@app.route('/api/stats', methods=['GET'])
def get_api_stats():
    """Get AWS API call statistics"""
    if face_processor and face_processor.rekognition:
        return jsonify(face_processor.rekognition.get_api_stats())
    return jsonify({'calls': {}, 'session_duration_seconds': 0, 'calls_per_minute': 0})

@app.route('/api/delete-all-faces', methods=['DELETE'])
def delete_all_faces():
    """Delete all faces from AWS Rekognition and local database"""
    try:
        # Delete from AWS Rekognition
        aws_deleted = 0
        if face_processor and face_processor.rekognition:
            aws_deleted = face_processor.rekognition.delete_all_faces()
        
        # Delete from local database
        db_deleted = 0
        if face_processor and face_processor.database:
            import sqlite3
            conn = sqlite3.connect(face_processor.database.db_path)
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) FROM faces')
            db_deleted = cursor.fetchone()[0]
            cursor.execute('DELETE FROM faces')
            cursor.execute('DELETE FROM recognition_log')
            conn.commit()
            conn.close()
        
        # Clear identified persons cache
        if face_processor:
            face_processor.identified_persons.clear()
            if hasattr(face_processor, 'recognition_attempts'):
                face_processor.recognition_attempts.clear()
        
        print(f"🗑️ Deleted {aws_deleted} faces from AWS, {db_deleted} from database", flush=True)
        return jsonify({
            'success': True,
            'aws_deleted': aws_deleted,
            'db_deleted': db_deleted
        })
    except Exception as e:
        print(f"Error deleting all faces: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/camera/connect', methods=['POST'])
def connect_camera():
    """Connect to a new RTSP stream or webcam"""
    global camera, current_rtsp_url, current_camera_type
    
    data = request.json
    rtsp_url = data.get('rtsp_url', '').strip()
    use_webcam = data.get('use_webcam', False)
    webcam_index = data.get('webcam_index', 0)
    
    try:
        with camera_lock:
            # Release old camera
            if camera:
                camera.release()
            
            # Connect to webcam
            if use_webcam:
                camera = RTSPCamera(use_webcam=True, webcam_index=webcam_index)
                current_camera_type = 'webcam'
                
                if camera.connect():
                    return jsonify({
                        'success': True,
                        'message': f'Webcam connected successfully (index {webcam_index})',
                        'camera_type': 'webcam',
                        'webcam_index': webcam_index
                    })
                else:
                    return jsonify({
                        'success': False,
                        'error': f'Failed to connect to webcam (index {webcam_index}). Try a different index (0, 1, 2, etc.)'
                    }), 400
            
            # Connect to RTSP
            if not rtsp_url:
                return jsonify({'error': 'RTSP URL is required when not using webcam'}), 400
            
            # Validate RTSP URL format
            if not rtsp_url.startswith('rtsp://'):
                return jsonify({'error': 'Invalid RTSP URL format. Must start with rtsp://'}), 400
            
            camera = RTSPCamera(rtsp_url=rtsp_url)
            current_rtsp_url = rtsp_url
            current_camera_type = 'rtsp'
            
            if camera.connect():
                return jsonify({
                    'success': True,
                    'message': 'Camera connected successfully',
                    'camera_type': 'rtsp',
                    'rtsp_url': rtsp_url.split('@')[1] if '@' in rtsp_url else 'hidden'
                })
            else:
                return jsonify({
                    'success': False,
                    'error': 'Failed to connect to RTSP stream. Check URL, network, and camera status.'
                }), 400
    except Exception as e:
        return jsonify({
            'success': False,
            'error': f'Error connecting to camera: {str(e)}'
        }), 500

@app.route('/api/camera/status', methods=['GET'])
def get_camera_status():
    """Get current camera connection status"""
    global camera, current_rtsp_url, current_camera_type
    
    with camera_lock:
        is_connected = camera is not None and camera.is_connected
        if current_camera_type == 'webcam':
            camera_info = f'Webcam (index {camera.webcam_index if camera else 0})'
            rtsp_url = None
        else:
            rtsp_url = current_rtsp_url.split('@')[1] if '@' in current_rtsp_url else current_rtsp_url if current_rtsp_url else 'Not set'
            camera_info = rtsp_url
    
    return jsonify({
        'connected': is_connected,
        'camera_type': current_camera_type,
        'rtsp_url': rtsp_url,
        'camera_info': camera_info,
        'full_url': current_rtsp_url if current_camera_type == 'rtsp' and current_rtsp_url else None
    })

if __name__ == '__main__':
    # Create uploads directory
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # Initialize camera and face processor - try webcam first
    print("🎥 Attempting to connect to webcam...")
    camera_connected = init_camera(use_webcam=True, webcam_index=0)
    
    if not camera_connected:
        print("⚠️  Webcam not available, server will start without camera")
        print("   You can connect webcam or RTSP from the web interface")
    
    # Start camera processing thread (will handle reconnection if needed)
    camera_thread = threading.Thread(target=camera_loop, daemon=True)
    camera_thread.start()
    
    print("\n" + "="*50)
    print("🚀 Starting Flask server...")
    print("="*50)
    print(f"📹 Camera Type: {current_camera_type}")
    if current_camera_type == 'webcam' and camera:
        print(f"🎥 Webcam Index: {camera.webcam_index if hasattr(camera, 'webcam_index') else 0}")
    else:
        print(f"📹 RTSP URL: {current_rtsp_url.split('@')[1] if '@' in current_rtsp_url else 'hidden'}")
    print(f"🌐 Server: http://localhost:5001")
    print(f"🔑 AWS Region: {os.getenv('AWS_REGION', 'us-east-1')}")
    print("="*50 + "\n")
    
    app.run(host='0.0.0.0', port=5001, debug=False, threaded=True)

