"""
YOLO-based face and person detector for better detection accuracy.
Uses YOLOv8 for person detection and face detection.
"""
import cv2
import numpy as np
from typing import List, Dict, Optional
import os

try:
    from ultralytics import YOLO
    YOLO_AVAILABLE = True
except ImportError:
    YOLO_AVAILABLE = False
    print("⚠️  YOLO not available, install with: pip install ultralytics")

class YOLOFaceDetector:
    """
    YOLO-based detector for faces and persons.
    Falls back to Haar Cascade if YOLO is not available.
    """
    def __init__(self):
        self.yolo_model = None
        self.use_yolo = False
        
        # Always initialize Haar Cascade for fallback/face detection within person regions
        self.face_cascade = cv2.CascadeClassifier(
            cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        )
        
        if YOLO_AVAILABLE:
            try:
                # Try to load YOLOv8n (nano - fastest) for person detection
                # This will auto-download on first use
                self.yolo_model = YOLO('yolov8n.pt')
                self.use_yolo = True
                print("✅ YOLO model loaded successfully")
            except Exception as e:
                print(f"⚠️  Could not load YOLO model: {e}")
                print("   Falling back to Haar Cascade")
                self.use_yolo = False
        
        if not self.use_yolo:
            print("✅ Using Haar Cascade as fallback")
    
    def detect_faces(self, frame: np.ndarray) -> List[Dict]:
        """
        Detect faces using YOLO (if available) or Haar Cascade.
        Returns list of detected faces with bounding boxes and quality metrics.
        """
        faces = []
        
        if frame is None or frame.size == 0:
            print("⚠️  Empty frame passed to detect_faces")
            return faces
        
        if self.use_yolo and self.yolo_model:
            try:
                # Run YOLO inference with lower confidence threshold for better detection
                results = self.yolo_model(frame, verbose=False, conf=0.15)
                
                for result in results:
                    boxes = result.boxes
                    for box in boxes:
                        # Get class ID and confidence
                        cls_id = int(box.cls[0])
                        conf = float(box.conf[0])
                        
                        # YOLO COCO classes: 0 = person
                        # For face detection, we'll use person detection and then look for faces
                        if cls_id == 0:  # Person detected
                            # Get bounding box coordinates
                            x1, y1, x2, y2 = box.xyxy[0].cpu().numpy()
                            x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
                            
                            # Ensure coordinates are within frame bounds
                            h, w = frame.shape[:2]
                            x1 = max(0, min(x1, w-1))
                            y1 = max(0, min(y1, h-1))
                            x2 = max(x1+1, min(x2, w))
                            y2 = max(y1+1, min(y2, h))
                            
                            # Extract person region
                            person_region = frame[y1:y2, x1:x2]
                            
                            if person_region.size > 0:
                                # Detect face within person region (UPPER portion only - faces are on heads!)
                                # Only search in top 35% of person region where face should be
                                person_height = y2 - y1
                                upper_region_height = int(person_height * 0.35)
                                upper_region = frame[y1:y1+upper_region_height, x1:x2]
                                
                                if upper_region.size > 0 and upper_region_height > 50:
                                    face_boxes = self._detect_face_in_region(upper_region, x1, y1)
                                    
                                    # Only use ACTUAL face detections with strict validation
                                    for face_box in face_boxes:
                                        fb = face_box['bounding_box']
                                        face_width = fb['width']
                                        face_height = fb['height']
                                        face_top = fb['top']
                                        
                                        # Validation checks to reject false positives:
                                        # 1. Face must be at least 100x100 pixels
                                        # 2. Face must be roughly square (aspect ratio 0.75-1.3)
                                        # 3. Face must be in upper 50% of frame
                                        aspect_ratio = face_width / max(face_height, 1)
                                        frame_height = frame.shape[0]
                                        
                                        is_valid_size = face_width >= 100 and face_height >= 100
                                        is_valid_ratio = 0.75 <= aspect_ratio <= 1.3
                                        is_in_upper_frame = face_top < frame_height * 0.5
                                        
                                        if is_valid_size and is_valid_ratio and is_in_upper_frame:
                                            faces.append(face_box)
                
                if len(faces) > 0:
                    print(f"✅ YOLO detected {len(faces)} face(s)")
                else:
                    # If YOLO didn't find faces, try Haar Cascade as fallback
                    print("⚠️  YOLO found no faces, trying Haar Cascade fallback...")
                    faces = self._detect_with_haar(frame)
                    if len(faces) > 0:
                        print(f"✅ Haar Cascade detected {len(faces)} face(s)")
            except Exception as e:
                print(f"⚠️  YOLO detection error: {e}")
                # Fallback to Haar Cascade
                faces = self._detect_with_haar(frame)
        else:
            # Use Haar Cascade
            print("Using Haar Cascade detector...")
            faces = self._detect_with_haar(frame)
        
        return faces
    
    def _detect_with_haar(self, frame: np.ndarray) -> List[Dict]:
        """Fallback Haar Cascade detection with strict validation"""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        detected = self.face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=5,  # More strict - require more neighbors
            minSize=(100, 100),  # Minimum 100x100 pixels
            maxSize=(600, 600),
            flags=cv2.CASCADE_SCALE_IMAGE
        )
        
        frame_height = frame.shape[0]
        faces = []
        for (x, y, w, h) in detected:
            # Strict validation: must be in upper 50% of frame and reasonable size
            if y > frame_height * 0.5:
                continue  # Skip detections in lower half of frame (likely body/coat)
            if w < 100 or h < 100:
                continue  # Too small
            
            aspect_ratio = w / max(h, 1)
            if aspect_ratio < 0.75 or aspect_ratio > 1.3:
                continue  # Not face-shaped
            
            face_region = frame[y:y+h, x:x+w]
            quality_score = self._assess_face_quality(face_region)
            
            faces.append({
                'bounding_box': {
                    'left': int(x),
                    'top': int(y),
                    'width': int(w),
                    'height': int(h)
                },
                'quality_score': float(quality_score),
                'is_good_quality': bool(quality_score > 0.4),
                'detection_method': 'haar'
            })
        
        if len(faces) > 0:
            print(f"✅ Haar Cascade detected {len(faces)} face(s)")
        
        return faces
    
    def _detect_face_in_region(self, region: np.ndarray, offset_x: int = 0, offset_y: int = 0) -> List[Dict]:
        """Detect faces within a region using Haar Cascade"""
        if region.size == 0 or region.shape[0] < 20 or region.shape[1] < 20:
            return []
        
        try:
            gray = cv2.cvtColor(region, cv2.COLOR_BGR2GRAY)
            detected = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=3,
                minSize=(20, 20),
                maxSize=(region.shape[1], region.shape[0])
            )
        except Exception as e:
            print(f"⚠️  Error in face detection: {e}")
            return []
        
        faces = []
        for (x, y, w, h) in detected:
            face_region = region[y:y+h, x:x+w]
            quality_score = self._assess_face_quality(face_region)
            
            faces.append({
                'bounding_box': {
                    'left': int(offset_x + x),
                    'top': int(offset_y + y),
                    'width': int(w),
                    'height': int(h)
                },
                'quality_score': float(quality_score),
                'is_good_quality': bool(quality_score > 0.4),
                'detection_method': 'yolo+haar'
            })
        
        return faces
    
    def _assess_face_quality(self, face_region: np.ndarray) -> float:
        """Assess face quality (simplified version)"""
        if face_region.size == 0:
            return 0.0
        
        gray = cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY)
        
        # Simple quality metrics
        quality_factors = []
        
        # Size score
        area = gray.shape[0] * gray.shape[1]
        size_score = min(1.0, area / 10000.0)
        quality_factors.append(size_score * 0.3)
        
        # Brightness score
        mean_brightness = np.mean(gray)
        brightness_score = 1.0 - abs(mean_brightness - 128) / 128.0
        quality_factors.append(brightness_score * 0.3)
        
        # Sharpness score
        laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
        sharpness_score = min(1.0, laplacian_var / 500.0)
        quality_factors.append(sharpness_score * 0.4)
        
        return sum(quality_factors)

