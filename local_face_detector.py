import cv2
import numpy as np
from typing import List, Dict, Tuple

class LocalFaceDetector:
    """
    Local face detection using OpenCV DNN.
    Detects faces without calling AWS API.
    Also checks face quality/angle to determine if face is looking at camera.
    """
    def __init__(self):
        # Load OpenCV DNN face detector
        self.net = None
        self.input_size = (300, 300)
        self.confidence_threshold = 0.5
        self._load_detector()
    
    def _load_detector(self):
        """Load OpenCV DNN face detector"""
        try:
            # Try to load the DNN model files
            # These are typically included with OpenCV or can be downloaded
            prototxt_path = None
            model_path = None
            
            # Try common paths for face detection models
            import os
            possible_paths = [
                ('opencv_face_detector.pbtxt', 'opencv_face_detector_uint8.pb'),
                ('deploy.prototxt', 'res10_300x300_ssd_iter_140000.caffemodel'),
            ]
            
            # For now, use Haar Cascade as fallback (always available)
            self.use_haar = True
            self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
            print("✅ Using Haar Cascade for local face detection")
        except Exception as e:
            print(f"⚠️  Error loading DNN detector, using Haar Cascade: {e}")
            self.use_haar = True
            self.face_cascade = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
    
    def detect_faces(self, frame: np.ndarray) -> List[Dict]:
        """
        Detect faces locally without calling AWS API.
        Returns list of detected faces with bounding boxes and quality metrics.
        """
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces = []
        
        if self.use_haar:
            # Use Haar Cascade detector with more sensitive parameters
            detected = self.face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.05,  # More sensitive (smaller steps)
                minNeighbors=3,    # Lower threshold (detect more faces)
                minSize=(20, 20),  # Smaller minimum size
                maxSize=(1000, 1000),  # Allow larger faces
                flags=cv2.CASCADE_SCALE_IMAGE
            )
            print(f"🔍 Detected {len(detected)} faces with Haar Cascade")
            
            for (x, y, w, h) in detected:
                face_region = frame[y:y+h, x:x+w]
                quality_score = self._assess_face_quality(face_region, gray[y:y+h, x:x+w])
                
                faces.append({
                    'bounding_box': {
                        'left': int(x),
                        'top': int(y),
                        'width': int(w),
                        'height': int(h)
                    },
                    'quality_score': quality_score,
                    'is_good_quality': quality_score > 0.4,  # Lower threshold (0.4 instead of 0.6)
                    'detection_method': 'local'
                })
        
        return faces
    
    def _assess_face_quality(self, face_region: np.ndarray, gray_face: np.ndarray) -> float:
        """
        Assess face quality to determine if person is looking at camera.
        Returns score from 0.0 to 1.0 (higher = better quality, facing camera)
        """
        if face_region.size == 0 or gray_face.size == 0:
            return 0.0
        
        quality_factors = []
        
        # 1. Face size (larger faces are usually better)
        face_area = gray_face.shape[0] * gray_face.shape[1]
        size_score = min(1.0, face_area / 10000.0)  # Normalize
        quality_factors.append(size_score * 0.2)
        
        # 2. Brightness/contrast (well-lit faces are better)
        mean_brightness = np.mean(gray_face)
        brightness_score = 1.0 - abs(mean_brightness - 128) / 128.0
        quality_factors.append(brightness_score * 0.2)
        
        # 3. Sharpness/blur (sharp faces are better)
        laplacian_var = cv2.Laplacian(gray_face, cv2.CV_64F).var()
        sharpness_score = min(1.0, laplacian_var / 500.0)
        quality_factors.append(sharpness_score * 0.3)
        
        # 4. Aspect ratio (faces should be roughly square/portrait)
        h, w = gray_face.shape[:2]
        aspect_ratio = w / h if h > 0 else 1.0
        # Ideal aspect ratio for faces is around 0.7-0.9
        aspect_score = 1.0 - abs(aspect_ratio - 0.8) / 0.8
        aspect_score = max(0.0, min(1.0, aspect_score))
        quality_factors.append(aspect_score * 0.15)
        
        # 5. Face symmetry (frontal faces are more symmetric)
        # Simple symmetry check using left/right halves
        if w > 10:
            left_half = gray_face[:, :w//2]
            right_half = cv2.flip(gray_face[:, w//2:], 1)
            # Resize to match
            if right_half.shape[1] != left_half.shape[1]:
                right_half = cv2.resize(right_half, (left_half.shape[1], left_half.shape[0]))
            if left_half.shape == right_half.shape:
                diff = np.abs(left_half.astype(float) - right_half.astype(float))
                symmetry_score = 1.0 - (np.mean(diff) / 255.0)
                quality_factors.append(symmetry_score * 0.15)
            else:
                quality_factors.append(0.5 * 0.15)  # Neutral score
        else:
            quality_factors.append(0.5 * 0.15)
        
        return sum(quality_factors)
    
    def is_face_looking_at_camera(self, face_region: np.ndarray) -> Tuple[bool, float]:
        """
        Determine if face is looking at camera.
        Returns (is_looking, confidence_score)
        """
        quality_score = self._assess_face_quality(face_region, cv2.cvtColor(face_region, cv2.COLOR_BGR2GRAY))
        is_looking = quality_score > 0.6  # Threshold
        return is_looking, quality_score

